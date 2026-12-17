"""Stream-parse the EP-Online total export (XML, ~8.5 GB unzipped) into a Parquet file of
residential energy labels, without unzipping it to disk.

Input : raw/v20261201_v4_xml.zip   (EP-Online openbare data, monthly total set)
Output: $CEVS_WORK/ep_online_amsterdam.parquet  (one row per residential certificate, Gebouwklasse W,
        postcodes 1000-1119 and 1380-1384 = Amsterdam incl. Weesp; exact buurt match happens later
        through the CBS postcode-huisnummer table). Written in batches to keep memory low.
"""
from pathlib import Path
import os, sys, time, zipfile
import pandas as pd
import pyarrow as pa, pyarrow.parquet as pq
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "raw" / "v20261201_v4_xml.zip"
OUT = Path(os.environ.get("CEVS_WORK", ROOT / "data")) / "ep_online_amsterdam.parquet"
NUMERIC = ["Bouwjaar", "GebruiksoppervlakteThermischeZone", "Energiebehoefte", "PrimaireFossieleEnergie",
           "AandeelHernieuwbareEnergie", "BerekendeCO2Emissie", "BerekendeEnergieverbruik"]


def in_amsterdam(pc):
    try:
        n = int((pc or "")[:4])
    except ValueError:
        return False
    return 1000 <= n <= 1119 or 1380 <= n <= 1384


def to_table(rows):
    df = pd.DataFrame(rows, columns=FIELDS)
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    schema = pa.schema([(f, pa.float64() if f in NUMERIC else pa.string()) for f in FIELDS])
    return pa.Table.from_pandas(df, schema=schema, preserve_index=False)
NS = "{http://schemas.ep-online.nl/EpbdExportTypesV4}"
FIELDS = ["Registratiedatum", "Opnamedatum", "GeldigTot", "Status", "Berekeningstype", "Gebouwklasse",
          "Gebouwtype", "Gebouwsubtype", "Postcode", "Huisnummer", "Huisletter", "Huisnummertoevoeging",
          "BAGVerblijfsobjectID", "Bouwjaar", "GebruiksoppervlakteThermischeZone", "Energieklasse",
          "Energiebehoefte", "PrimaireFossieleEnergie", "AandeelHernieuwbareEnergie",
          "BerekendeCO2Emissie", "BerekendeEnergieverbruik"]


def main():
    rows, n, kept, writer, t0 = [], 0, 0, None, time.time()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SRC) as z, z.open(z.namelist()[0]) as fh:
        for _, el in etree.iterparse(fh, events=("end",), tag=NS + "Pandcertificaat", huge_tree=True):
            n += 1
            if el.findtext(NS + "Gebouwklasse") == "W" and in_amsterdam(el.findtext(NS + "Postcode")):
                rows.append({f: el.findtext(NS + f) for f in FIELDS})
            el.clear()
            while el.getprevious() is not None:
                del el.getparent()[0]
            if len(rows) >= 100_000:
                t = to_table(rows); kept += len(rows); rows = []
                writer = writer or pq.ParquetWriter(OUT, t.schema)
                writer.write_table(t)
            if n % 500_000 == 0:
                print(f"{n:,} certificates read, {kept + len(rows):,} Amsterdam residential, {time.time()-t0:.0f}s", flush=True)
    if rows:
        t = to_table(rows); kept += len(rows)
        writer = writer or pq.ParquetWriter(OUT, t.schema)
        writer.write_table(t)
    writer.close()
    print(f"DONE: {n:,} certificates, {kept:,} Amsterdam residential -> {OUT} ({time.time()-t0:.0f}s)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
