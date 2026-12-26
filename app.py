import streamlit as st
import requests, pandas as pd, math
from ddgs import DDGS
from urllib.parse import urlparse

st.set_page_config(page_title="AURETAN Lead Hunter", page_icon="🧵", layout="wide")
st.title("🧵 AURETAN UNIFORM LEAD HUNTER")
st.caption("Independent public-web and geo-radius search · No Emergent credits or paid LLM")
st.info("Public listings are not confirmed purchase enquiries. Open each original source and verify before contacting.")

def distance(a,b,c,d):
    r=6371
    p1,p2=math.radians(a),math.radians(c)
    dp=math.radians(c-a); dl=math.radians(d-b)
    x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(math.sqrt(x))

def geo(q):
    res=requests.get("https://nominatim.openstreetmap.org/search",
      params={"q":q,"format":"jsonv2","limit":1},
      headers={"User-Agent":"AURETAN-Uniform-Lead-Hunter/1.0"},timeout=25)
    res.raise_for_status()
    data=res.json()
    if not data: raise ValueError("Location not found. Check city/state/PIN.")
    return float(data[0]["lat"]),float(data[0]["lon"])

def nearby(lat,lon,km):
    rad=int(km*1000)
    parts=[]
    for obj in ["node","way","relation"]:
        parts += [f'{obj}(around:{rad},{lat},{lon})[amenity~"school|college|hospital"];',
                  f'{obj}(around:{rad},{lat},{lon})[tourism~"hotel|motel"];',
                  f'{obj}(around:{rad},{lat},{lon})[industrial];']
    q="[out:json][timeout:30];("+"".join(parts)+");out center tags;"
    last=None
    for endpoint in ["https://overpass-api.de/api/interpreter","https://overpass.kumi.systems/api/interpreter"]:
        try:
            rr=requests.post(endpoint,data={"data":q},headers={"User-Agent":"AURETAN-Lead-Hunter/1.0"},timeout=45)
            rr.raise_for_status()
            items=rr.json().get("elements",[])
            out=[]
            for e in items:
                t=e.get("tags",{}); name=t.get("name") or t.get("name:en")
                la=e.get("lat",e.get("center",{}).get("lat")); lo=e.get("lon",e.get("center",{}).get("lon"))
                if not name or la is None or lo is None: continue
                dist=distance(lat,lon,float(la),float(lo))
                if dist>km: continue
                typ="School / College" if t.get("amenity") in ["school","college"] else "Hospital" if t.get("amenity")=="hospital" else "Hotel" if t.get("tourism") else "Industrial unit"
                out.append({"Priority":"POTENTIAL — listing only","Business":name,"Category":typ,"Distance KM":round(dist,1),
                  "Evidence":"No uniform enquiry established; OpenStreetMap listing only.","Phone":t.get("phone",""),
                  "Email":t.get("email",""),"Website":t.get("website",""),"Source":"OpenStreetMap",
                  "Source URL":f'https://www.openstreetmap.org/{e.get("type")}/{e.get("id")}'})
            return out
        except Exception as ex: last=ex
    raise RuntimeError(str(last))

def web_search(city,state,product,buyer,limit):
    terms={"Both":["uniform fabric required enquiry","school uniform tender supplier quotation","stitched uniform requirement tender"],
      "Uniform Fabric":["uniform fabric required supplier enquiry","school uniform fabric tender quotation"],
      "Stitched Uniform":["stitched school uniform supplier tender","industrial uniform stitching requirement"]}
    cats={"All buyer categories":["school college","factory industry","hospital hotel","security agency","uniform manufacturer"],
      "Schools & Colleges":["school college"],"Uniform Manufacturers":["uniform manufacturer"],
      "Factories & Industries":["factory industry"],"Hospitals & Hotels":["hospital hotel"],"Security Agencies":["security agency"]}
    queries=[f'"{city}" "{state}" {c} {t}' for c in cats[buyer] for t in terms[product]]
    out=[]
    with DDGS() as ddgs:
        for q in queries[:10]:
            try:
                for r in ddgs.text(q,max_results=limit):
                    url=r.get("href") or r.get("url") or ""
                    if not url: continue
                    title=r.get("title",""); body=r.get("body","")
                    s=(title+" "+body).lower()
                    hot=["uniforms required","uniform fabric required","uniform supplier required","request for quotation","rfq","uniform tender","supply of uniforms","uniform stitching required"]
                    warm=["new school","new college","new factory","uniform manufacturer","staff uniform","school uniform"]
                    level="HOT SIGNAL — verify notice" if any(x in s for x in hot) else "WARM SIGNAL — verify" if any(x in s for x in warm) else "POTENTIAL — weak signal"
                    out.append({"Priority":level,"Business":title or urlparse(url).netloc,"Category":buyer,
                      "Distance KM":"","Evidence":body,"Phone":"","Email":"","Website":urlparse(url).netloc,
                      "Source":"Public web search","Source URL":url})
            except Exception as ex: st.warning("A web query could not complete: "+str(ex)[:120])
    seen=set(); unique=[]
    for x in out:
        key=x["Source URL"].split("#")[0].rstrip("/").lower()
        if key not in seen: seen.add(key); unique.append(x)
    return unique

with st.sidebar:
    st.header("Search settings")
    mode=st.selectbox("Search mode",["Geo-radius + public web","Public web only","Nearby institutions only"])
    city=st.text_input("City / Area","Dharmapuri")
    state=st.text_input("State","Tamil Nadu")
    pin=st.text_input("PIN code (optional)")
    radius=st.selectbox("Radius (KM)",[5,10,25,50,100,200,300,500],index=3)
    buyer=st.selectbox("Buyer category",["All buyer categories","Schools & Colleges","Uniform Manufacturers","Factories & Industries","Hospitals & Hotels","Security Agencies"])
    product=st.selectbox("Product",["Both","Uniform Fabric","Stitched Uniform"])
    limit=st.slider("Web results per query",3,12,6)

if st.button("🔎 START INDEPENDENT SEARCH",type="primary",use_container_width=True):
    if not city.strip() or not state.strip():
        st.error("Enter city and state.")
    else:
        rows=[]
        if mode!="Public web only":
            try:
                with st.spinner("Geocoding and searching nearby institutions…"):
                    query=", ".join(x for x in [pin.strip(),city.strip(),state.strip(),"India"] if x)
                    lat,lon=geo(query)
                    rows += nearby(lat,lon,radius)
                st.success("Nearby institution search completed.")
            except Exception as ex: st.error("Geo search issue: "+str(ex))
        if mode!="Nearby institutions only":
            with st.spinner("Searching public web pages for uniform requirements…"):
                rows += web_search(city.strip(),state.strip(),product,buyer,limit)
            st.success("Public web search completed.")
        seen=set(); final=[]
        for x in rows:
            k=x["Source URL"].split("#")[0].rstrip("/").lower()
            if k not in seen: seen.add(k); final.append(x)
        st.session_state["leads"]=final

if "leads" in st.session_state:
    df=pd.DataFrame(st.session_state["leads"])
    st.subheader("Results")
    hot=int(df["Priority"].str.startswith("HOT").sum()) if len(df) else 0
    warm=int(df["Priority"].str.startswith("WARM").sum()) if len(df) else 0
    a,b,c=st.columns(3); a.metric("Results",len(df)); b.metric("Hot signals",hot); c.metric("Warm signals",warm)
    st.warning("HOT/WARM are text signals, not verified orders. Confirm the original notice or enquiry manually.")
    filt=st.radio("Filter",["All","HOT","WARM","POTENTIAL"],horizontal=True)
    if filt!="All": df=df[df["Priority"].str.startswith(filt)]
    st.dataframe(df,use_container_width=True,hide_index=True,column_config={"Source URL":st.column_config.LinkColumn("Original source",display_text="Open source")})
    st.download_button("⬇ Download CSV for Excel",df.to_csv(index=False).encode("utf-8-sig"),"auretan_leads.csv","text/csv",use_container_width=True)
else:
    st.write("Choose location, radius and buyer type in the sidebar, then start a search.")

st.caption("No Emergent credits. No paid AI model. Free public endpoints may rate-limit or be unavailable.")
