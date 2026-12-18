"""Write tableau/CEVS_dashboard_starter.twb: both data sources (GeoJSON units, CSV pillars), the parameters
p_City / p_Scenario and all calculated fields from docs/tableau_dashboard.md, plus five empty sheets.
Paths point to data/tableau/ in this project folder (absolute, Windows-style).

Usage: python python/make_tableau_starter.py   (re-run if the project folder moves)
"""
from pathlib import Path, PureWindowsPath
import xml.etree.ElementTree as ET
import os, sys

ROOT = Path(__file__).resolve().parents[1]
# On Windows use the real path; when generated elsewhere, CEVS_WIN_ROOT gives the Windows project path
WIN_ROOT = os.environ.get("CEVS_WIN_ROOT") or (str(ROOT) if sys.platform.startswith("win") else None)
DATA_DIR = str(PureWindowsPath(WIN_ROOT) / "data" / "tableau").replace("\\", "/")
OUT = ROOT / "tableau" / "CEVS_dashboard_starter.twb"

CITIES = ["Amsterdam", "Essen", "Madrid", "Warsaw"]
SCEN = ["45/30/25 (building-led)", "35/35/30 (balanced)", "30/30/40 (location-led)"]
P_CITY, P_SCEN = "[Parameters].[Parameter 1]", "[Parameters].[Parameter 2]"
PILLAR_COLS = [("unit_id", "string"), ("city", "string"), ("unit_name", "string"), ("cevs_s1", "real"),
               ("grade_s1", "string"), ("pillar", "string"), ("pillar_score", "real"), ("weight_s1", "real"),
               ("contribution_s1", "real")]


def q(s):
    return f'"{s}"'


def calc(parent, cid, caption, formula, datatype, role="measure", type_="quantitative"):
    c = ET.SubElement(parent, "column", caption=caption, datatype=datatype, name=f"[{cid}]", role=role, type=type_)
    ET.SubElement(c, "calculation", {"class": "tableau", "formula": formula})


def parameters(dss):
    ds = ET.SubElement(dss, "datasource", hasconnection="false", inline="true", name="Parameters", version="18.1")
    ET.SubElement(ds, "aliases", enabled="yes")
    for pid, cap, members in [("Parameter 1", "p_City", CITIES), ("Parameter 2", "p_Scenario", SCEN)]:
        c = ET.SubElement(ds, "column", {"caption": cap, "datatype": "string", "name": f"[{pid}]",
                                          "param-domain-type": "list", "role": "measure", "type": "nominal",
                                          "value": q(members[0])})
        ET.SubElement(c, "calculation", {"class": "tableau", "formula": q(members[0])})
        m = ET.SubElement(c, "members")
        for v in members:
            ET.SubElement(m, "member", value=q(v))


def federated(dss, name, caption, conn_name, conn_attrs, relation_attrs, csv_cols=None):
    ds = ET.SubElement(dss, "datasource", caption=caption, inline="true", name=name, version="18.1")
    conn = ET.SubElement(ds, "connection", {"class": "federated"})
    ncs = ET.SubElement(conn, "named-connections")
    nc = ET.SubElement(ncs, "named-connection", caption=caption, name=conn_name)
    ET.SubElement(nc, "connection", conn_attrs)
    rel = ET.SubElement(conn, "relation", dict(connection=conn_name, type="table", **relation_attrs))
    if csv_cols:
        cols = ET.SubElement(rel, "columns", {"character-set": "UTF-8", "header": "yes", "locale": "en_US",
                                              "separator": ","})
        for i, (n, t) in enumerate(csv_cols):
            ET.SubElement(cols, "column", datatype=t, name=n, ordinal=str(i))
    return ds


def main():
    if not WIN_ROOT:
        sys.exit("Set CEVS_WIN_ROOT to the Windows project path (or run this on Windows).")
    wb = ET.Element("workbook", {"original-version": "18.1", "source-build": "2023.1.0 (20231.23.0310.1045)",
                                 "source-platform": "win", "version": "18.1",
                                 "xmlns:user": "http://www.tableausoftware.com/xml/user"})
    ET.SubElement(wb, "preferences")
    dss = ET.SubElement(wb, "datasources")
    parameters(dss)

    units = federated(dss, "federated.cevs_units_geojson", "CEVS units (map)", "ogrdirect.cevs_units",
                      {"class": "ogrdirect", "directory": DATA_DIR, "filename": "cevs_units.geojson"},
                      {"name": "cevs_units.geojson", "table": "[cevs_units.geojson]"})
    calc(units, "Calc_CEVS_selected", "CEVS (selected)",
         f'CASE {P_SCEN} WHEN {q(SCEN[0])} THEN [cevs_s1] WHEN {q(SCEN[1])} THEN [cevs_s2] ELSE [cevs_s3] END', "real")
    calc(units, "Calc_Grade_selected", "Grade (selected)",
         f'CASE {P_SCEN} WHEN {q(SCEN[0])} THEN [grade_s1] WHEN {q(SCEN[1])} THEN [grade_s2] ELSE [grade_s3] END',
         "string", role="dimension", type_="nominal")
    calc(units, "Calc_In_city", "In selected city", f"[city] = {P_CITY}", "boolean", role="dimension", type_="nominal")
    calc(units, "Calc_Grade_label", "Grade label", 'IFNULL([Calc_Grade_selected], "n/a")', "string",
         role="dimension", type_="nominal")
    calc(units, "Calc_Share_AB", "Share A/B (selected)",
         'SUM(IIF([Calc_Grade_selected] <= "B", 1, 0)) / COUNT([Calc_Grade_selected])', "real")

    pillars = federated(dss, "federated.cevs_pillars_long_csv", "CEVS pillars (long)", "textscan.cevs_pillars",
                        {"class": "textscan", "directory": DATA_DIR, "filename": "cevs_pillars_long.csv",
                         "password": "", "server": ""},
                        {"name": "cevs_pillars_long.csv", "table": "[cevs_pillars_long#csv]"}, csv_cols=PILLAR_COLS)
    calc(pillars, "Calc_In_city_p", "In selected city", f"[city] = {P_CITY}", "boolean", role="dimension",
         type_="nominal")

    sheets = ["1 Map - CEVS by neighbourhood", "2 Price vs CEVS", "3 Pillar breakdown", "4 Grade distribution",
              "5 KPI tiles"]
    ws_root = ET.SubElement(wb, "worksheets")
    for s in sheets:
        ws = ET.SubElement(ws_root, "worksheet", name=s)
        t = ET.SubElement(ws, "table")
        v = ET.SubElement(t, "view")
        ET.SubElement(v, "datasources")
        ET.SubElement(v, "aggregation", value="true")
        ET.SubElement(t, "style")
        panes = ET.SubElement(t, "panes")
        pane = ET.SubElement(panes, "pane")
        pv = ET.SubElement(pane, "view")
        ET.SubElement(pv, "breakdown", value="auto")
        ET.SubElement(pane, "mark", {"class": "Automatic"})
        ET.SubElement(t, "rows")
        ET.SubElement(t, "cols")
    wins = ET.SubElement(wb, "windows", {"source-height": "30"})
    for i, s in enumerate(sheets):
        w = ET.SubElement(wins, "window", {"class": "worksheet", "name": s})
        if i == 0:
            w.set("maximized", "true")
        cards = ET.SubElement(w, "cards")       # standard sheet layout, as Tableau writes it
        left = ET.SubElement(ET.SubElement(cards, "edge", name="left"), "strip", size="160")
        for c in ("pages", "filters", "marks"):
            ET.SubElement(left, "card", type=c)
        top = ET.SubElement(cards, "edge", name="top")
        for size, c in (("2147483647", "columns"), ("2147483647", "rows"), ("31", "title")):
            ET.SubElement(ET.SubElement(top, "strip", size=size), "card", type=c)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(wb)
    OUT.write_text("<?xml version='1.0' encoding='utf-8' ?>\n" + ET.tostring(wb, encoding="unicode"), encoding="utf-8")
    print(f"wrote {OUT} (data from {DATA_DIR})")


if __name__ == "__main__":
    main()
