import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from types import SimpleNamespace
import tornado.ioloop
import tornado.web
import json
import uuid
import hashlib
import html
from openai import OpenAI
from services.analysis import (
    fallback_answer,
    fallback_attribute_summary,
    llm_answer,
    llm_attribute_summary,
    row_context,
)
from services.article_loader import fetch_article_html, parse_article_html
from services.attribute_pool import build_attribute_pool
from services.config import get_llm_config
from services.llm_client import LLMClient
from services.llm_client import prompt_article_body
from services.models import CompareSession
from services.outline_matcher import build_outline_matches
from services.pipeline import align_attribute_pools, normalize_attribute_pair, rank_rows, split_mixed_unit_metric_rows
from services.session_store import SessionStore
from services.text_attribute_pairs import (
    build_paired_text_attributes,
    build_rule_paired_text_attributes,
    build_text_evidence_candidates,
)
from services.wiki_url import WikiUrlError, parse_english_wikipedia_url
from tool.obtainHtml import obtain_html
from tool.chart_formats import (
    get_bar_chart_format,
    get_pie_chart_format,
    get_line_chart_format,
    get_horizontal_bar_chart_format,
    get_histogram_format,
    get_stacked_bar_chart_format,
    get_scatter_plot_format,
    get_radar_chart_format,
    get_table_format
)
from tool.json_extractor import extract_json
import re
from urllib.parse import urlparse

# System message used to guide the model
system_messages = [
    {"role": "system", "content": "You are an expert in comparative reading assistance. You can compare two articles, determine whether article content can be visualized, and extract the relevant visualization data."},
]

# Stores the comparison result
comparison_result = ""  # Compared article content
SESSION_STORE = SessionStore()
BLOCKING_EXECUTOR = ThreadPoolExecutor(max_workers=4)
ARTICLE_HTML_CACHE: dict[str, str] = {}
ARTICLE_HTML_CACHE_LOCK = Lock()
COMPARE_CACHE_VERSION = "compare-session-v8"
TEXT_EVIDENCE_CANDIDATE_LIMIT = 80

def make_messages(input: str, n: int = 20) -> list:
    """
    Build a message list for each request. Keep the latest n messages and ensure the system message is always included.
    """
    # First add the user’s latest question to the history
    messages = [{
        "role": "user",
        "content": input,  
    }]
    
    # Build a new message list
    new_messages = []
    new_messages.extend(system_messages)  # Add the system message
    
    # Ensure there are no more than n history entries
    if len(messages) > n:
        messages = messages[-n:]
    
    new_messages.extend(messages)  # Add history messages
    return new_messages

def chat(input: str) -> str:
    """
    Converse with the model and return its response. Supports multi-turn conversation.
    """
    config = get_llm_config()
    if not config.enabled:
        return json.dumps({
            "error": "OpenAI API is not configured",
            "message": "Please set OPENAI_API_KEY, OPENAI_MODEL, and OPENAI_BASE_URL and try again"
        }, ensure_ascii=False)

    client = OpenAI(
        api_key=config.api_key,
        base_url=config.base_url,
        timeout=config.timeout_seconds,
        max_retries=0,
    )
    retry_attempts = 3
    for attempt in range(retry_attempts):
        try:
            completion = client.chat.completions.create(
                model=config.model,
                messages=make_messages(input),
                temperature=0.3,
            )

            # Get the model response and return it
            assistant_message = completion.choices[0].message
            return assistant_message.content
        except Exception as e:
            if "rate_limit_reached_error" in str(e):
                # print(f"Rate limit reached, retrying in 30 seconds... (Attempt {attempt+1}/{retry_attempts})")
                time.sleep(30)  # Wait 30 seconds before retrying
            else:
                # print(f"Error occurred: {str(e)}")
                break
    return json.dumps({
        "error": "OpenAI API call failed",
        "message": "Please check the API configuration or try again later"
    })


class ApiHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
        self.set_header("Content-Type", "application/json; charset=UTF-8")

    def options(self):
        self.set_status(204)
        self.finish()

    def read_json(self):
        try:
            data = json.loads(self.request.body or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.write_error_json(400, "Invalid JSON body")
            return None
        if not isinstance(data, dict):
            self.write_error_json(400, "JSON body must be an object")
            return None
        return data

    def write_error_json(self, status_code: int, message: str):
        self.set_status(status_code)
        self.write(json.dumps({"error": message}, ensure_ascii=False))


class CompareSessionHandler(ApiHandler):
    async def post(self):
        data = self.read_json()
        if data is None:
            return

        left_url = str(data.get("leftUrl") or "").strip()
        right_url = str(data.get("rightUrl") or "").strip()
        left_content = str(data.get("leftContent") or "").strip()
        right_content = str(data.get("rightContent") or "").strip()
        if not left_url and not left_content:
            self.write_error_json(400, "leftUrl or leftContent is required")
            return
        if not right_url and not right_content:
            self.write_error_json(400, "rightUrl or rightContent is required")
            return

        try:
            left_wiki = _parse_compare_source(data, "left")
            right_wiki = _parse_compare_source(data, "right")
        except WikiUrlError as error:
            self.write_error_json(400, str(error))
            return

        force_refresh = data.get("forceRefresh") is True
        left_display_title = _display_title(data.get("leftTitle"))
        right_display_title = _display_title(data.get("rightTitle"))
        pair_key = _pair_cache_key(left_wiki, right_wiki)
        if not force_refresh:
            cached_session = SESSION_STORE.get_by_pair_key(pair_key)
            if cached_session is not None:
                payload = cached_session.to_dict()
                payload["fromCache"] = True
                self.write(json.dumps(payload, ensure_ascii=False))
                return

        status_code, payload = await tornado.ioloop.IOLoop.current().run_in_executor(
            BLOCKING_EXECUTOR,
            _create_compare_session_payload,
            left_wiki,
            right_wiki,
            force_refresh,
            pair_key,
            left_display_title,
            right_display_title,
        )
        if status_code != 200:
            self.write_error_json(status_code, payload["error"])
            return
        self.write(json.dumps(payload, ensure_ascii=False))


def _create_compare_session_payload(
    left_wiki,
    right_wiki,
    force_refresh=False,
    pair_key=None,
    left_display_title=None,
    right_display_title=None,
) -> tuple[int, dict]:
    warnings = []
    config = get_llm_config()
    llm_client = LLMClient(config) if config.enabled else None
    if not config.enabled:
        warnings.append("OPENAI_API_KEY is not configured; text attribute extraction is disabled")

    try:
        left_article = parse_article_html(
            _fetch_article_html_cached(left_wiki, force_refresh),
            side="left",
            title=left_display_title or left_wiki.title,
            url=left_wiki.display_url,
            revision=left_wiki.revision,
            source_kind=getattr(left_wiki, "source_kind", "wikipedia") or "wikipedia",
        )
        right_article = parse_article_html(
            _fetch_article_html_cached(right_wiki, force_refresh),
            side="right",
            title=right_display_title or right_wiki.title,
            url=right_wiki.display_url,
            revision=right_wiki.revision,
            source_kind=getattr(right_wiki, "source_kind", "wikipedia") or "wikipedia",
        )
    except Exception as error:
        return 502, {"error": f"Failed to load source pages: {error}"}
    _attach_manual_input_content(left_article, left_wiki)
    _attach_manual_input_content(right_article, right_wiki)

    left_pool, right_pool = _build_attribute_pools(left_article, right_article, llm_client)
    paired_left_attrs, paired_right_attrs, paired_alignments = _build_paired_text_alignments(
        left_article,
        right_article,
        left_pool,
        right_pool,
        llm_client,
    )
    left_pool = left_pool + paired_left_attrs
    right_pool = right_pool + paired_right_attrs
    outline_matches = build_outline_matches(
        left_article.get("outline", []),
        right_article.get("outline", []),
    )
    aligned_attributes = paired_alignments + _without_duplicate_alignments(
        align_attribute_pools(left_pool, right_pool),
        paired_alignments,
    )
    rows = [
        row
        for alignment in aligned_attributes
        for row in split_mixed_unit_metric_rows(_normalize_session_alignment(alignment))
    ]
    ranked_rows = rank_rows(rows)

    source_map = {}
    left_article = dict(left_article)
    right_article = dict(right_article)
    source_map.update(left_article.pop("sourceMap", {}) or {})
    source_map.update(right_article.pop("sourceMap", {}) or {})

    session = CompareSession(
        session_id=str(uuid.uuid4()),
        articles={"left": left_article, "right": right_article},
        outline_matches=outline_matches,
        attribute_pools={"left": left_pool, "right": right_pool},
        aligned_attributes=[
            {
                "leftId": alignment["left"]["id"],
                "rightId": alignment["right"]["id"],
                "label": alignment["label"],
            }
            for alignment in aligned_attributes
        ],
        ranked_rows=ranked_rows,
        source_map=source_map,
        warnings=warnings,
    )
    SESSION_STORE.save(session, pair_key=pair_key)
    payload = session.to_dict()
    payload["fromCache"] = False
    return 200, payload


def _parse_compare_source_url(url: str):
    try:
        return parse_english_wikipedia_url(url)
    except WikiUrlError:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise WikiUrlError("Only en.wikipedia.org or public http(s) URLs are supported")
        normalized_url = parsed.geturl()
        title = _generic_page_title(parsed)
        return SimpleNamespace(
            title=title,
            normalized_url=normalized_url,
            display_url=normalized_url,
            revision=None,
            source_kind="web",
        )


def _parse_compare_source(data: dict, side: str):
    content = str(data.get(f"{side}Content") or "").strip()
    title = _display_title(data.get(f"{side}Title")) or f"Manual {side} article"
    if content:
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
        manual_url = f"manual://{side}/{digest}"
        return SimpleNamespace(
            title=title,
            normalized_url=manual_url,
            display_url=manual_url,
            revision=None,
            source_kind="manual",
            content=content,
        )
    return _parse_compare_source_url(str(data.get(f"{side}Url") or "").strip())


def _display_title(value):
    title = str(value or "").strip()
    if not title:
        return None
    return title[:120]


def _fetch_article_html_cached(wiki, force_refresh=False) -> str:
    cache_key = _article_cache_key(wiki)
    if not force_refresh:
        with ARTICLE_HTML_CACHE_LOCK:
            cached_html = ARTICLE_HTML_CACHE.get(cache_key)
        if cached_html is not None:
            return cached_html

    if getattr(wiki, "source_kind", "") == "manual":
        html = _manual_article_html(getattr(wiki, "content", ""), getattr(wiki, "title", "Manual article"))
    elif getattr(wiki, "source_kind", "") == "web":
        html = _fetch_generic_page_html(wiki.display_url)
    else:
        html = fetch_article_html(wiki.title, wiki.revision)
    with ARTICLE_HTML_CACHE_LOCK:
        ARTICLE_HTML_CACHE[cache_key] = html
    return html


def _fetch_generic_page_html(url: str) -> str:
    import requests

    response = requests.get(url, headers={"User-Agent": "WikiCompare/0.1"}, timeout=20)
    response.raise_for_status()
    return response.text


def _manual_article_html(content: str, title: str) -> str:
    paragraphs = [
        " ".join(block.split())
        for block in re.split(r"\n\s*\n+", str(content or "").strip())
        if " ".join(block.split())
    ]
    if not paragraphs and str(content or "").strip():
        paragraphs = [" ".join(str(content).split())]
    body = "\n".join(f"<p>{html.escape(paragraph)}</p>" for paragraph in paragraphs)
    return (
        "<html><body><main>"
        f"<h1>{html.escape(str(title or 'Manual article'))}</h1>"
        f"{body}"
        "</main></body></html>"
    )


def _attach_manual_input_content(article: dict, source) -> None:
    if getattr(source, "source_kind", "") != "manual":
        return
    article["inputContent"] = getattr(source, "content", "")


def _generic_page_title(parsed) -> str:
    path_parts = [part for part in parsed.path.split("/") if part]
    if path_parts:
        return path_parts[-1].replace("-", " ").replace("_", " ").strip() or parsed.netloc
    return parsed.netloc


def _article_cache_key(wiki) -> str:
    return f"{wiki.normalized_url}|revision={wiki.revision or ''}"


def _pair_cache_key(left_wiki, right_wiki) -> str:
    return "|".join(
        [
            COMPARE_CACHE_VERSION,
            _article_cache_key(left_wiki),
            _article_cache_key(right_wiki),
        ]
    )


def _build_attribute_pools(left_article, right_article, llm_client):
    with ThreadPoolExecutor(max_workers=2) as executor:
        left_future = executor.submit(build_attribute_pool, left_article, "left", llm_client)
        right_future = executor.submit(build_attribute_pool, right_article, "right", llm_client)
        return left_future.result(), right_future.result()


def _build_paired_text_alignments(left_article, right_article, left_pool, right_pool, llm_client):
    if llm_client is None or not hasattr(llm_client, "extract_text_attribute_pairs"):
        return build_rule_paired_text_attributes(left_article, right_article, left_pool, right_pool)

    left_candidates = build_text_evidence_candidates(
        left_article,
        "left",
        limit=TEXT_EVIDENCE_CANDIDATE_LIMIT,
    )
    right_candidates = build_text_evidence_candidates(
        right_article,
        "right",
        limit=TEXT_EVIDENCE_CANDIDATE_LIMIT,
    )
    left_body = prompt_article_body(left_article, "left")
    right_body = prompt_article_body(right_article, "right")
    if not left_body.get("paragraphs") or not right_body.get("paragraphs"):
        return build_rule_paired_text_attributes(left_article, right_article, left_pool, right_pool)

    infobox_context = {
        "left": _pool_context(left_pool),
        "right": _pool_context(right_pool),
    }
    try:
        pair_response = llm_client.extract_text_attribute_pairs(
            left_body=left_body,
            right_body=right_body,
            infobox_context=infobox_context,
            left_candidates=left_candidates,
            right_candidates=right_candidates,
        )
    except Exception:
        return build_rule_paired_text_attributes(left_article, right_article, left_pool, right_pool)
    pair_response = _review_text_pair_response(
        llm_client,
        left_body=left_body,
        right_body=right_body,
        infobox_context=infobox_context,
        pair_response=pair_response,
    )

    paired_result = build_paired_text_attributes(
        left_article,
        right_article,
        pair_response,
        left_pool,
        right_pool,
        require_extracted_values_for_visual=True,
    )
    if paired_result[2]:
        return paired_result
    if hasattr(llm_client, "review_text_attribute_pairs"):
        if _uses_manual_content(left_article, right_article):
            return build_rule_paired_text_attributes(left_article, right_article, left_pool, right_pool)
        return paired_result
    return build_rule_paired_text_attributes(left_article, right_article, left_pool, right_pool)


def _review_text_pair_response(llm_client, *, left_body, right_body, infobox_context, pair_response):
    if not hasattr(llm_client, "review_text_attribute_pairs"):
        return pair_response
    try:
        return llm_client.review_text_attribute_pairs(
            left_body=left_body,
            right_body=right_body,
            infobox_context=infobox_context,
            pair_response=pair_response,
        )
    except Exception:
        return {"pairs": []}


def _uses_manual_content(left_article, right_article) -> bool:
    return any(
        str(article.get("sourceKind") or "").lower() == "manual"
        for article in (left_article, right_article)
        if isinstance(article, dict)
    )


def _merge_paired_text_results(primary, fallback):
    primary_left, primary_right, primary_alignments = primary
    fallback_left, fallback_right, fallback_alignments = fallback
    if not primary_alignments or not fallback_alignments:
        return primary

    left_attrs = list(primary_left)
    right_attrs = list(primary_right)
    alignments = list(primary_alignments)
    seen = {
        _text_alignment_key(alignment)
        for alignment in alignments
        if _text_alignment_key(alignment)
    }
    for fallback_alignment in fallback_alignments:
        key = _text_alignment_key(fallback_alignment)
        if not key or key in seen:
            continue
        index = len(left_attrs) + 1
        left_attr = dict(fallback_alignment["left"])
        right_attr = dict(fallback_alignment["right"])
        left_attr["id"] = f"left-attr-paired-text-fallback-{index}"
        right_attr["id"] = f"right-attr-paired-text-fallback-{index}"
        left_attrs.append(left_attr)
        right_attrs.append(right_attr)
        alignments.append({"left": left_attr, "right": right_attr, "label": fallback_alignment["label"]})
        seen.add(key)
    return left_attrs, right_attrs, alignments


def _text_alignment_key(alignment):
    if not isinstance(alignment, dict):
        return ""
    label = str(alignment.get("label") or "").strip().lower()
    left = alignment.get("left", {}) if isinstance(alignment.get("left"), dict) else {}
    right = alignment.get("right", {}) if isinstance(alignment.get("right"), dict) else {}
    return "|".join(
        [
            label,
            str(left.get("valueText") or "").strip().lower(),
            str(right.get("valueText") or "").strip().lower(),
        ]
    )


def _pool_context(pool):
    context = []
    for item in pool:
        if not isinstance(item, dict):
            continue
        context.append(
            {
                "key": item.get("key"),
                "valueText": item.get("valueText"),
                "source": item.get("source"),
            }
        )
        if len(context) >= 24:
            break
    return context


def _without_duplicate_alignments(alignments, paired_alignments):
    paired_pairs = {
        (alignment.get("left", {}).get("id"), alignment.get("right", {}).get("id"))
        for alignment in paired_alignments
        if isinstance(alignment, dict)
    }
    paired_left_ids = {
        alignment.get("left", {}).get("id")
        for alignment in paired_alignments
        if isinstance(alignment, dict)
    }
    paired_right_ids = {
        alignment.get("right", {}).get("id")
        for alignment in paired_alignments
        if isinstance(alignment, dict)
    }
    return [
        alignment
        for alignment in alignments
        if (alignment.get("left", {}).get("id"), alignment.get("right", {}).get("id")) not in paired_pairs
        and alignment.get("left", {}).get("id") not in paired_left_ids
        and alignment.get("right", {}).get("id") not in paired_right_ids
        and not (paired_alignments and _is_rule_text_alignment(alignment))
    ]


def _is_rule_text_alignment(alignment):
    left = alignment.get("left", {}) if isinstance(alignment, dict) else {}
    right = alignment.get("right", {}) if isinstance(alignment, dict) else {}
    return (
        str(left.get("source") or "").lower() == "main_text"
        and str(right.get("source") or "").lower() == "main_text"
        and "-attr-rule-text-" in str(left.get("id") or "")
        and "-attr-rule-text-" in str(right.get("id") or "")
    )


def _normalize_session_alignment(alignment):
    row = normalize_attribute_pair(
        alignment["left"],
        alignment["right"],
        alignment["label"],
    )
    if alignment["left"].get("source") == "main_text" and alignment["right"].get("source") == "main_text":
        row["sourceKind"] = "main_text"
    return row


def _align_exact_lowercase_keys(
    left_pool: list[dict],
    right_pool: list[dict],
) -> list[dict]:
    right_by_key = {
        _alignment_key(attribute.get("key")): attribute
        for attribute in right_pool
        if _alignment_key(attribute.get("key"))
    }
    alignments = []
    for left_attribute in left_pool:
        key = _alignment_key(left_attribute.get("key"))
        if not key or key not in right_by_key:
            continue
        alignments.append(
            {
                "left": left_attribute,
                "right": right_by_key[key],
                "label": left_attribute.get("key") or right_by_key[key].get("key") or key,
            }
        )
    return alignments


def _alignment_key(value) -> str:
    return str(value or "").strip().lower()


class AnalyzeAttributeHandler(ApiHandler):
    def post(self):
        data = self.read_json()
        if data is None:
            return

        session_id = str(data.get("sessionId") or "").strip()
        attribute_id = str(data.get("attributeId") or "").strip()
        if not session_id:
            self.write_error_json(400, "sessionId is required")
            return
        if not attribute_id:
            self.write_error_json(400, "attributeId is required")
            return

        session = SESSION_STORE.get(session_id)
        if session is None:
            self.write_error_json(404, "Session not found")
            return

        row = row_context(session, attribute_id)
        if row is None:
            self.write_error_json(404, "Attribute not found")
            return

        result = None
        config = get_llm_config()
        if config.enabled:
            try:
                result = llm_attribute_summary(LLMClient(config), row, session.source_map, session.articles)
            except Exception as error:
                print(f"LLM attribute analysis failed, using fallback: {error}")
        if result is None:
            result = fallback_attribute_summary(row, session.source_map, session.articles)
        self.write(json.dumps(result, ensure_ascii=False))


class AskHandlerV2(ApiHandler):
    def post(self):
        data = self.read_json()
        if data is None:
            return

        session_id = str(data.get("sessionId") or "").strip()
        question = str(data.get("question") or "").strip()
        conversation_history = data.get("conversationHistory")
        if not session_id:
            self.write_error_json(400, "sessionId is required")
            return
        if not question:
            self.write_error_json(400, "question is required")
            return

        session = SESSION_STORE.get(session_id)
        if session is None:
            self.write_error_json(404, "Session not found")
            return

        result = None
        config = get_llm_config()
        if config.enabled:
            try:
                result = llm_answer(
                    LLMClient(config),
                    session,
                    question,
                    conversation_history=conversation_history,
                )
            except Exception as error:
                print(f"LLM question answering failed, using fallback: {error}")
        if result is None:
            result = fallback_answer(session, question)
        self.write(json.dumps(result, ensure_ascii=False))

class GPTCompareHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            text1 = data.get("text1")
            text2 = data.get("text2")
            #print("Comparing text 1 and text 2")

            # Comparison logic
            global comparison_result
            comparison_result = chat(f"Please compare the content of the following two articles:\nArticle 1:\n{text1}\nArticle 2:\n{text2}")
            # print(f"Comparison result: {comparison_result}")
            self.write(json.dumps({"result": comparison_result}))
        except Exception as e:
            self.write(json.dumps({
                "error": str(e),
                "message": "Error comparing articles"
            }))

# Added AnalyzeChartHandler and GPTAskChartHandler
class AnalyzeChartHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            chart_data = data.get("chartData")
            chart_type = data.get("chartType")

            # print("Received chart data:", chart_data)  # debug log
            # print("Received chart type:", chart_type)  # debug log

            # Call the LLM to analyze the chart
            analysis_result = chat(f"""
            Please analyze the following chart data:
            - Chart type：{chart_type}
            - Chart data：{json.dumps(chart_data, ensure_ascii=False)}
            Please summarize the chart’s key data points and your analysis conclusion. For the key data points, only state which point it is and the key reason. Keep the response as concise and clear as possible. The conclusion should also be concise. Format the final output neatly and do not add a summary sentence.
            """)

            # print("LLM analysis result:", analysis_result)  # debug log

            # Return the analysis result
            self.write(json.dumps({
                "analysis": analysis_result  # Ensure the returned field is analysis
            }))
        except Exception as e:
            # print("Chart analysis failed:", str(e))  # debug log
            self.write(json.dumps({
                "error": str(e),
                "message": "Chart analysis failed"
            }))

class GPTAskChartHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            question = data.get("question")
            chart_data = data.get("chartData")
            chart_type = data.get("chartType")

            # Converse using chart data and the user question
            answer = chat(f"""
            Here is the chart data:
            - Chart type：{chart_type}
            - Chart data：{json.dumps(chart_data, ensure_ascii=False)}
            User question:{question}
            """)

            self.write(json.dumps({"answer": answer}))
        except Exception as e:
            self.write(json.dumps({
                "error": str(e),
                "message": "Error while asking the question"
            }))

class GPTAskHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            question = data.get("question")
            global comparison_result  # Get the comparison result
            # print(f"User question: {question}, context: {comparison_result}")
            
            # Converse using the comparison result and the user question
            conversation_input = f"Here is the article comparison result:\n{comparison_result}\nUser question:\n{question}"
            answer = chat(conversation_input)  # Get the GPT response
            self.write(json.dumps({"answer": answer}))
        except Exception as e:
            self.write(json.dumps({
                "error": str(e),
                "message": "Error while asking the question"
            }))


class MergedJsonsHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            text1 = data.get("text1")
            text2 = data.get("text2")
            # yes_no = chat(f"""
            #                      Please determine whether{text1} and {text2}the content is suitable for extracting data for visualization，If either one is unsuitable, return "no"; otherwise return "yes".
            #                      **Expected output**: Your response should be a single word from ["yes", "no"], without any extra explanation or reason.""")
            
            # if yes_no == 'no':
            #     # Return the result directly and stop further execution
            #     self.write(json.dumps({
            #         "data_classification": "",
            #         "json_data": "",
            #         "yes_no":"no"
            #     }))
            #     return
            suitable_charts = ["Line Chart","Scatter Chart","Bar Chart","Stacked Bar Chart"]
            chart_classification = chat(f"""
            From the following list {suitable_charts}, choose the most suitable chart type for visualizing {text1}, and also suitable for visualizing {text2}.
            Expected output: your response should be a single word from the following list{suitable_charts}，No extra explanation or reason is needed.
            """)
            chart_classification = chart_classification.strip()
            #print("chart_classification：", chart_classification)

            # Choose the corresponding JSON format based on the chart type
            if chart_classification == "Bar Chart":
                json_format = get_bar_chart_format()
            elif chart_classification == "Pie Chart":
                json_format = get_pie_chart_format()
            elif chart_classification == "Line Chart":
                json_format = get_line_chart_format()
            elif chart_classification == "Horizontal Bar Chart":
                json_format = get_horizontal_bar_chart_format()
            elif chart_classification == "Histogram":
                json_format = get_histogram_format()
            elif chart_classification == "Stacked Bar Chart":
                json_format = get_stacked_bar_chart_format()
            elif chart_classification == "Scatter Chart":
                json_format = get_scatter_plot_format()
            elif chart_classification == "Radar Chart":
                json_format = get_radar_chart_format()
            else:
                json_format = []

            # Extract data and convert it into standard JSON format
            json1_data = chat(f"""
            Extract the data needed to visualize {text1} as {chart_classification}. The extracted data must be complete and reasonable. If the data is tabular, extract all rows without omitting anything. If a data value is 0, do not omit it. Output the result in the JSON format shown below (the content must be analyzed and match the extracted data): {json_format}
            Expected output: your response should be a brace-wrapped JSON object that follows the required format
            (for example: 1. do not add or remove parentheses or commas; 2. attribute values must be correct; 3. do not add any extra explanation or reason),
            Also, do not include any extra explanation outside the braces, and replace non-numeric values with 0 (for example, null or undefined).
            """)
            json2_data = chat(f"""
            Extract the data needed to visualize {text2} as {chart_classification}. The extracted data must be complete and reasonable. If the data is tabular, extract all rows without omitting anything. If a data value is 0, do not omit it. Output the result in the JSON format shown below (the content must be analyzed and match the extracted data): {json_format}
            Expected output: your response should be a brace-wrapped JSON object that follows the required format
            (for example: 1. do not add or remove parentheses or commas; 2. attribute values must be correct; 3. do not add any extra explanation or reason),
            Also, do not include any extra explanation outside the braces, and replace non-numeric values with 0 (for example, null or undefined).
            """)
            # Call the function to extract JSON data
            json1_data = extract_json(json1_data)
            json2_data = extract_json(json2_data)
            # Merge JSON data
            json_data = chat(f"""
            Please merge the two JSON objects {json1_data} and {json2_data}. The merged result must include all data from both JSON objects, and its JSON structure must match the two inputs.
            Expected output: your response should be a brace-wrapped JSON object that follows the required format
            (for example: 1. do not add or remove parentheses or commas; 2. attribute values must be correct; 3. do not add any extra explanation or reason),
            Also, do not include any extra explanation outside the braces, and replace non-numeric values with 0 (for example, null or undefined).""")
            # Call the function to extract JSON data
            json_data = extract_json(json_data)
            #print("json1:",json1_data)
            #print("json2:",json2_data)
            #print("json:",json_data)
            # Return the result
            self.write(json.dumps({
                "chart_classification": chart_classification,
                "json_data": json_data,
                "div1_json": json1_data,
                "div3_json": json2_data,
                "yes_no":"yes"
            }))
        except Exception as e:
            # Catch all exceptions and return a JSON-formatted error message
            self.write(json.dumps({
                "error": str(e),
                "message": "Error processing article content"
            }))

class ProcessTextHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            text = data.get("text")

            # Determine the text type
            data_type = chat(f"""
                            Classify the following content'{text}'into the following three categories，First determine whether the content contains data that can be visualized. If it does, do not consider the non-visual data category below; otherwise, consider that category last:
                            1. Paragraph Data: data scattered within text paragraphs that can be represented in chart form, such as statistics, proportions, or trend descriptions. These data usually appear in natural language but include concrete numbers or quantifiable information.
                            **Examples**: statistical numbers (such as "47 points"), proportions (such as "attracted 6,300 spectators, nearly half of Glens Falls’ 14,354 population"), and trend descriptions (such as "advanced to the NCAA tournament second round for the second consecutive year").
                            2. Tabular Data: data presented in table form, usually including rows and columns, used to systematically present numeric or categorical data for analysis and comparison. Tabular data can be used directly to generate charts.
                            **Examples**: data tables (such as player points, rebounds, assists, and similar statistics) and time-series data (such as game scores on different dates).
                            3. Non-Visual Data: data that is unsuitable or cannot be presented in chart form, such as text descriptions, theoretical concepts, personal opinions, or subjective evaluations. Such data usually needs text or narrative to convey its meaning.
                            **Examples**: text descriptions (such as “Fredette became a ‘pop-culture legend’”), theoretical concepts (such as “Jimmermania”), and personal opinions or subjective evaluations (such as “President Obama said: ‘Incredible. He’s the best scorer in the country. Very talented.’”).
                            **Expected output**: Your response should be a single word from ["Paragraph", "Tabular", "Non-Visual"], without any extra explanation or reason.""")
            data_type = data_type.strip()
            #print("data_type:", data_type)

            if data_type == 'Non-Visual':
                # Return the result directly and stop further execution
                self.write(json.dumps({
                    "data_type": data_type,
                    "data_classification": "",
                    "json_data": ""
                }))
                return

            # Data classification
            data_classification = chat(f"""
            Classify {text} according to the following data categories:
            - Value: quantifiable numeric data such as money amounts, quantities, and temperatures.
            - Proportional: the share of each part in the whole, such as percentages and ratios.
            - Categorical: no numeric values, only distinctions between categories.
            - Distribution: shows how data are distributed across ranges, such as frequency distributions and central tendencies.
            - Comparison: used to compare differences between groups.
            - Relational: used to show relationships or correlations between different variables.
            - Trend: shows how data change over time, such as sales over time.
            Expected output: your response should be a single word from the following list ["Value", "Proportional", "Categorical", "Distribution", "Comparison", "Relational", "Trend"]，No extra explanation or reason is needed.""")
            data_classification = data_classification.strip()
            #print("data_classification:", data_classification)

            # Determine the appropriate visualization type based on the classification
            if data_classification == "Value":
                suitable_charts = ["Line Chart"]
            elif data_classification == "Proportional":
                suitable_charts = ["Line Chart","Scatter Chart"]
            elif data_classification == "Categorical":
                suitable_charts = ["Bar Chart"]
            elif data_classification == "Distribution":
                suitable_charts = ["Histogram"]
            elif data_classification == "Comparison":
                suitable_charts = ["Bar Chart", "Stacked Bar Chart", "Line Chart"]
            elif data_classification == "Relational":
                suitable_charts = ["Scatter Chart"]
            elif data_classification == "Trend":
                suitable_charts = ["Line Chart"]
            else:
                suitable_charts = []

            # Determine the suitable chart type
            chart_classification = chat(f"""
            From the following list {suitable_charts}, choose the most suitable chart type for visualizing {text}.
            Expected output: your response should be a single word from the following list{suitable_charts}，No extra explanation or reason is needed.
            """)
            chart_classification = chart_classification.strip()
            #print("chart_classification：", chart_classification)

            # Choose the corresponding JSON format based on the chart type
            if chart_classification == "Bar Chart":
                json_format = get_bar_chart_format()
            elif chart_classification == "Pie Chart":
                json_format = get_pie_chart_format()
            elif chart_classification == "Line Chart":
                json_format = get_line_chart_format()
            elif chart_classification == "Horizontal Bar Chart":
                json_format = get_horizontal_bar_chart_format()
            elif chart_classification == "Histogram":
                json_format = get_histogram_format()
            elif chart_classification == "Stacked Bar Chart":
                json_format = get_stacked_bar_chart_format()
            elif chart_classification == "Scatter Chart":
                json_format = get_scatter_plot_format()
                #print("format:",json_format)
            elif chart_classification == "Radar Chart":
                json_format = get_radar_chart_format()
            else:
                json_format = []

            # Extract data and convert it into standard JSON format
            json_data = chat(f"""
            Extract the data needed to visualize {text} as {chart_classification}. Keep the extracted data as complete as possible and output it using the JSON format shown below (the content must be analyzed and match the extracted data): {json_format}
            Expected output: your response should be a brace-wrapped JSON object that follows the required format
            (for example: 1. do not add or remove parentheses or commas; 2. attribute values must be correct; 3. do not add any extra explanation or reason),
            Also, do not include any extra explanation outside the braces, and replace non-numeric values with 0 (for example, null or undefined).
            """)
            #print('classification:',chart_classification)
            #print("format:",json_format)
            #print("###:",json_data)
            # Call the function to extract JSON data
            json_data = extract_json(json_data)
            #print("json_data:",json_data)

            # Return the result
            self.write(json.dumps({
                "data_type": data_type,
                "chart_classification": chart_classification,
                "json_data": json_data
            }))
        except Exception as e:
            # Catch all exceptions and return a JSON-formatted error message
            self.write(json.dumps({
                "error": str(e),
                "message": "Error processing article content"
            }))

class MainHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def get(self):
        self.write("Welcome to the Tornado Server!")

class HtmlHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def get(self):
        url = self.get_argument('url')
        html = obtain_html(url)  # Get HTML content
        if(type(html) == str):
            self.write(html)
        self.write('error')

class OutlineMatchHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            outline1 = data.get("outline1")
            outline2 = data.get("outline2")

            # Use the LLM for text matching
            match_result = chat(f"""
            Input parameters{outline1}  and  {outline2}:
                These two parameters are arrays，containing chapter information for each outline。
                Each chapter item should be an object，containing at least two fields：
                id：a unique chapter identifier。
                text：the text content of the chapter title。
            Example input：
            const outline1 = [
                {{id: "heading-0", text: "Introduction to AI" }},
                {{id: "heading-1", text: "Machine Learning Basics" }}];
            
            const outline2 = [
                {{id: "heading-0", text: "AI Introduction" }},
                {{id: "heading-1", text: "Basics of Machine Learning"}}];

            If the chapter titles in outline1 and outline2 are considered similar, then the IDs of those two chapters should be matched together.
            Expected output: your response should be a brace-wrapped JSON object with no extra explanation or reason.
            Example output：
            {{
                {{leftId: "heading-0", rightId: "heading-0"}},
                {{leftId: "heading-1", rightId: "heading-1"}}
            }}
            """)

            # Parse the matching result returned by the LLM (Assuming the response is an array)
            try:
                # If the LLM returns an array, use it directly
                match_result = match_result
            except Exception as e:
                match_result = []

            #print("match_result:",match_result)
            # Return the matching result
            self.write(json.dumps({
                "match_result": match_result  # Return the matched result array directly
            }))
        except Exception as e:
            self.write(json.dumps({
                "error": str(e),
                "message": "Error during text matching"
            }))



class AskInfoboxHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")

    def options(self):
        self.set_status(204)
        self.finish()

    def post(self):
        try:
            data = json.loads(self.request.body)
            question = data.get("question")
            left_infobox = data.get("leftInfobox", {})
            right_infobox = data.get("rightInfobox", {})

            if not question:
                raise ValueError("The question cannot be empty")

            # Handle a normal question
            prompt = f"""
            User question: {question}
            
            Response requirements:
            1、Decide whether infobox data is needed. If so, answer strictly based on the provided infobox data below.
            2. If the data is insufficient or the question cannot be answered, state that clearly.
            3. Do not rely on any knowledge or information other than terminology explanations.
            4. Use concise and clear language.
            
            Left infobox data:
            {json.dumps(left_infobox, indent=2, ensure_ascii=False)}
            
            Right infobox data:
            {json.dumps(right_infobox, indent=2, ensure_ascii=False)}
            """
            
            analysis_result = chat(prompt)
            self.write(json.dumps({"answer": analysis_result}))
            
        except Exception as e:
            self.write(json.dumps({"error": str(e)}))
def make_app():
    return tornado.web.Application([
        (r"/", MainHandler),
        (r"/api/compare-session", CompareSessionHandler),
        (r"/api/analyze-attribute", AnalyzeAttributeHandler),
        (r"/api/ask", AskHandlerV2),
        (r"/html", HtmlHandler),
        (r"/gpt_compare", GPTCompareHandler),
        (r"/gpt_ask", GPTAskHandler),
        (r"/process_text", ProcessTextHandler),
        (r"/merged_json", MergedJsonsHandler),
        (r"/analyze_chart", AnalyzeChartHandler),
        (r"/gpt_ask_chart", GPTAskChartHandler),
        (r"/outline_match", OutlineMatchHandler),
    ], debug=True)

if __name__ == "__main__":
    app = make_app()
    app.listen(8888)  # Listen on port 8888
    print("Server is running on http://localhost:8888")
    tornado.ioloop.IOLoop.current().start()
