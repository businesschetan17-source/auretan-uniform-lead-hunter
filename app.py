import math
import re
from urllib.parse import urlparse

import pandas as pd
import requests
import streamlit as st
from ddgs import DDGS

st.set_page_config(page_title="AURETAN Uniform Lead Hunter V2", page_icon="🧵", layout="wide")

st.title("🧵 AURETAN UNIFORM LEAD HUNTER V2")
st.caption("Evidence-first public procurement and uniform buying enquiry search · No paid LLM or Emergent credits")
st.info(
    "A business directory entry is NOT a buying lead. HOT/WARM labels require a public buying or procurement signal. "
    "Always open the original source and verify the notice before contacting."
)

USER_AGENT = "AURETAN-Uniform-Lead-Hunter/2.0 (public business enquiry research)"
TIMEOUT = 30

BUYER_TERMS = {
    "Schools & Colleges": [
        "school uniform", "college uniform", "student uniform", "school uniform fabric"
    ],
    "Hospitals & Healthcare": [
        "hospital staff uniform", "nurse uniform", "medical staff uniform", "scrubs uniform"
    ],
    "Hotels & Hospitality": [
        "hotel staff uniform", "hospitality uniform", "restaurant staff uniform"
    ],
    "Factories & Industries": [
        "industrial uniform", "factory worker uniform", "industrial workwear", "employee uniform"
    ],
    "Security Agencies": [
        "security guard uniform", "security agency uniform", "security staff uniform"
    ],
    "Uniform Manufacturers & Dealers": [
        "uniform fabric bulk purchase", "uniform fabric supplier", "uniform stitching", "uniform manufacturer"
    ],
    "Government & Other Institutions": [
        "department uniform supply", "staff uniform supply", "institutional uniform"
    ],
}

PRODUCT_TERMS = {
    "Both Fabric & Stitched Uniform": [
        "uniform fabric supply tender",
        "stitched uniform supply tender",
        "uniform supplier required",
        "uniform purchase enquiry",
        "uniform quotation invited",
        "uniform procurement RFQ",
    ],
    "Uniform Fabric Only": [
        "uniform fabric required",
        "uniform fabric supply tender",
        "bulk uniform fabric purchase",
        "uniform cloth supplier RFQ",
    ],
    "Stitched Uniform Only": [
        "stitched uniform required",
        "stitched uniform supply tender",
        "uniform stitching work order",
        "readymade uniform procurement",
    ],
}

HOT_TERMS = [
    "request for quotation", "rfq", "tender", "bid invited", "bids invited",
    "quotation invited", "supply of uniforms", "uniforms required",
    "uniform required", "uniform fabric required", "purchase of uniforms",
    "procurement of uniforms", "uniform supply", "uniform stitching required",
    "rate contract", "financial bid", "technical bid", "work order",
]
WARM_TERMS = [
    "vendor registration", "vendor empanelment", "supplier empanelment",
    "expression of interest", "eoi", "pre qualification", "pre-qualification",
    "upcoming tender", "annual procurement", "annual uniform", "inviting suppliers",
]
UNIFORM_TERMS = [
    "uniform", "uniforms", "workwear", "work wear", "school dress",
    "staff clothing", "nurse wear", "scrubs",
]


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def geocode(place):
    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": place, "format": "jsonv2", "limit": 1, "countrycodes": "in"},
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    if not data:
        raise ValueError("Location not found. Check city, state or PIN code.")
    return float(data[0]["lat"]), float(data[0]["lon"])


def nearby_directory_listings(lat, lon, radius_km, selected_categories):
    """Optional directory discovery only. Never promoted to HOT/WARM."""
    radius_m = int(radius_km * 1000)
    filters = []
    if any(x in selected_categories for x in ["Schools & Colleges"]):
        filters += ['node(around:{r},{a},{b})[amenity~"school|college"];',
                    'way(around:{r},{a},{b})[amenity~"school|college"];']
    if "Hospitals & Healthcare" in selected_categories:
        filters += ['node(around:{r},{a},{b})[amenity~"hospital|clinic"];',
                    'way(around:{r},{a},{b})[amenity~"hospital|clinic"];']
    if "Hotels & Hospitality" in selected_categories:
        filters += ['node(around:{r},{a},{b})[tourism~"hotel|motel|guest_house"];',
                    'way(around:{r},{a},{b})[tourism~"hotel|motel|guest_house"];']
    if "Factories & Industries" in selected_categories:
        filters += ['node(around:{r},{a},{b})[landuse=industrial];',
                    'way(around:{r},{a},{b})[landuse=industrial];']
    if "Security Agencies" in selected_categories:
        filters += ['node(around:{r},{a},{b})[office=security];',
                    'way(around:{r},{a},{b})[office=security];']

    if not filters:
        return []

    query_parts = [f.format(r=radius_m, a=lat, b=lon) for f in filters]
    query = "[out:json][timeout:35];(" + "".join(query_parts) + ");out center tags;"
    last_error = None
    for endpoint in [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]:
        try:
            resp = requests.post(
                endpoint, data={"data": query},
                headers={"User-Agent": USER_AGENT}, timeout=45
            )
            resp.raise_for_status()
            rows = []
            for item in resp.json().get("elements", []):
                tags = item.get("tags", {})
                name = tags.get("name") or tags.get("name:en")
                center = item.get("center", {})
                item_lat = item.get("lat", center.get("lat"))
                item_lon = item.get("lon", center.get("lon"))
                if not name or item_lat is None or item_lon is None:
                    continue
                dist = haversine_km(lat, lon, float(item_lat), float(item_lon))
                if dist > radius_km:
                    continue
                rows.append({
                    "Lead status": "UNVERIFIED — directory listing only",
                    "Buyer / business": name,
                    "Buyer category": "Directory listing",
                    "Product need": "",
                    "Location": "",
                    "Distance (km)": round(dist, 1),
                    "Buying evidence": "No public uniform purchase enquiry found. OpenStreetMap listing only.",
                    "Contact person": "",
                    "Phone": tags.get("phone", ""),
                    "Email": tags.get("email", ""),
                    "Website": tags.get("website", ""),
                    "Published date": "",
                    "Source type": "OpenStreetMap directory",
                    "Original source": f"https://www.openstreetmap.org/{item.get('type')}/{item.get('id')}",
                })
            return rows
        except Exception as exc:
            last_error = exc
    raise RuntimeError(str(last_error))


def classify_result(title, body):
    text = f"{title or ''} {body or ''}".lower()
    has_uniform_context = any(term in text for term in UNIFORM_TERMS)
    hot_hits = [term for term in HOT_TERMS if term in text]
    warm_hits = [term for term in WARM_TERMS if term in text]

    # A generic tender/RFQ without a uniform/workwear context is not a uniform lead.
    if has_uniform_context and hot_hits:
        return "HOT — explicit buying/procurement signal", "Matched: " + ", ".join(hot_hits[:3])
    if has_uniform_context and warm_hits:
        return "WARM — supplier/upcoming procurement signal", "Matched: " + ", ".join(warm_hits[:3])
    return "UNVERIFIED — no clear buying evidence", "Search result does not prove a current uniform purchase requirement."


def extract_contacts(text):
    text = text or ""
    emails = sorted(set(re.findall(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, re.I)))
    phones = sorted(set(re.findall(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)", text)))
    phones = [re.sub(r"\s+", " ", x).strip(" .-") for x in phones]
    return (phones[0] if phones else ""), (emails[0] if emails else "")


def build_queries(city, state, product, categories):
    queries = []
    product_phrases = PRODUCT_TERMS[product]
    for category in categories:
        for buyer_phrase in BUYER_TERMS[category]:
            for product_phrase in product_phrases[:4]:
                queries.append((category, f'"{city}" "{state}" "{buyer_phrase}" "{product_phrase}" India'))
    # Official procurement portals are included as targeted searches.
    for domain in ["eprocure.gov.in", "gem.gov.in", "tntenders.gov.in", "etenders.gov.in"]:
        queries.append(("Government & Other Institutions",
                        f'site:{domain} "{city}" uniform tender OR uniform supply'))
    # Keep order while removing duplicate query strings.
    unique = []
    seen = set()
    for category, query in queries:
        if query not in seen:
            seen.add(query)
            unique.append((category, query))
    return unique


def search_public_web(city, state, product, categories, per_query, max_queries):
    output = []
    queries = build_queries(city, state, product, categories)[:max_queries]
    with DDGS() as ddgs:
        for category, query in queries:
            try:
                results = ddgs.text(query, max_results=per_query)
                for result in results or []:
                    url = result.get("href") or result.get("url") or ""
                    if not url.startswith(("http://", "https://")):
                        continue
                    title = result.get("title", "") or ""
                    body = result.get("body", "") or ""
                    status, reason = classify_result(title, body)
                    phone, email = extract_contacts(title + " " + body)
                    parsed = urlparse(url)
                    output.append({
                        "Lead status": status,
                        "Buyer / business": title or parsed.netloc,
                        "Buyer category": category,
                        "Product need": product,
                        "Location": f"{city}, {state}",
                        "Distance (km)": "",
                        "Buying evidence": (body[:900] + ("…" if len(body) > 900 else "")) or reason,
                        "Evidence keywords": reason,
                        "Contact person": "",
                        "Phone": phone,
                        "Email": email,
                        "Website": parsed.netloc,
                        "Published date": result.get("date", "") or result.get("published", ""),
                        "Source type": "Public web search",
                        "Original source": url,
                    })
            except Exception as exc:
                st.warning(f"One public search could not complete: {str(exc)[:160]}")
    # Deduplicate by canonical URL.
    unique, seen = [], set()
    for row in output:
        key = row["Original source"].split("#")[0].rstrip("/").lower()
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique, len(queries)


with st.sidebar:
    st.header("Search settings")
    city = st.text_input("City / town / area", "Dharmapuri")
    state = st.text_input("State", "Tamil Nadu")
    pin = st.text_input("PIN code (optional)", "")
    radius = st.selectbox("Nearby radius (km)", [5, 10, 25, 50, 100, 200, 300, 500], index=3)
    categories = st.multiselect(
        "Buyer categories",
        list(BUYER_TERMS.keys()),
        default=list(BUYER_TERMS.keys()),
    )
    product = st.selectbox("Product requirement", list(PRODUCT_TERMS.keys()))
    per_query = st.slider("Results per search query", 3, 10, 5)
    max_queries = st.slider("Maximum targeted queries", 5, 60, 30, step=5)
    include_directory = st.checkbox(
        "Also show nearby directory listings (NOT buying leads)", value=False
    )

st.subheader("Search for real uniform buying signals")
st.write(
    "Searches public web pages for tenders, RFQs, quotation invitations, uniform supply requirements "
    "and supplier registration notices. Nearby directory listings are kept separate."
)

if st.button("🔎 FIND REAL UNIFORM BUYING LEADS", type="primary", use_container_width=True):
    if not city.strip() or not state.strip():
        st.error("Please enter both city/area and state.")
    elif not categories:
        st.error("Select at least one buyer category.")
    else:
        all_rows = []
        location_text = ", ".join(x for x in [pin.strip(), city.strip(), state.strip(), "India"] if x)
        with st.spinner("Searching public procurement notices and uniform enquiries…"):
            try:
                web_rows, query_count = search_public_web(
                    city.strip(), state.strip(), product, categories, per_query, max_queries
                )
                all_rows.extend(web_rows)
                st.success(f"Completed {query_count} targeted public-web searches.")
            except Exception as exc:
                st.error(f"Public web search failed: {str(exc)[:250]}")
                web_rows = []

        if include_directory:
            with st.spinner("Finding nearby directory listings (not purchase leads)…"):
                try:
                    lat, lon = geocode(location_text)
                    directory_rows = nearby_directory_listings(lat, lon, radius, categories)
                    all_rows.extend(directory_rows)
                    st.info(f"Added {len(directory_rows)} nearby directory listings separately.")
                except Exception as exc:
                    st.warning(f"Nearby directory search could not complete: {str(exc)[:200]}")

        # Keep confirmed-signal and unverified rows distinct; no directory item can be HOT/WARM.
        df_all = pd.DataFrame(all_rows)
        if not df_all.empty:
            df_all = df_all.drop_duplicates(subset=["Original source"], keep="first")
        st.session_state["auretan_v2_all"] = df_all
        st.session_state["auretan_v2_query_count"] = query_count if "query_count" in locals() else 0

if "auretan_v2_all" in st.session_state:
    df_all = st.session_state["auretan_v2_all"]
    st.subheader("Search results")
    if df_all.empty:
        st.warning("No public results were returned. Try a nearby city, a wider radius, or fewer categories.")
    else:
        hot_count = int(df_all["Lead status"].str.startswith("HOT").sum())
        warm_count = int(df_all["Lead status"].str.startswith("WARM").sum())
        unverified_count = int(df_all["Lead status"].str.startswith("UNVERIFIED").sum())
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total results", len(df_all))
        c2.metric("HOT signals", hot_count)
        c3.metric("WARM signals", warm_count)
        c4.metric("Unverified", unverified_count)

        st.warning(
            "HOT/WARM are evidence-based search signals, not guaranteed orders. "
            "Open the original notice and confirm buyer, deadline, quantity, eligibility and contact details."
        )
        view = st.radio(
            "Show",
            ["Buying signals only (HOT + WARM)", "All results including unverified"],
            horizontal=True,
        )
        if view.startswith("Buying"):
            shown = df_all[df_all["Lead status"].str.startswith(("HOT", "WARM"))].copy()
        else:
            shown = df_all.copy()

        if shown.empty:
            st.info(
                "No HOT/WARM buying signal was found in this search. This is intentional: "
                "the app will not promote ordinary business listings as purchase enquiries."
            )
        else:
            st.dataframe(
                shown,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Original source": st.column_config.LinkColumn(
                        "Original source", display_text="Open source"
                    )
                },
            )
            csv = shown.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                "⬇ Download displayed leads as CSV",
                csv,
                "auretan_uniform_buying_leads_v2.csv",
                "text/csv",
                use_container_width=True,
            )

        with st.expander("View all raw results / unverified listings"):
            st.dataframe(df_all, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇ Download all results as CSV",
                df_all.to_csv(index=False).encode("utf-8-sig"),
                "auretan_all_search_results_v2.csv",
                "text/csv",
                use_container_width=True,
            )
else:
    st.caption("Choose buyer categories, product and location in the sidebar, then start a search.")

st.divider()
st.caption(
    "Source coverage depends on public search indexing and free endpoint availability. "
    "No private databases, social-media logins or paid data APIs are accessed. "
    "A missing result does not prove that no buyer exists."
)
