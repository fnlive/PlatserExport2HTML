import subprocess
from pathlib import Path
import os
from datetime import datetime
from html import escape
import shutil
from pathlib import Path

from qgis.core import (
    Qgis, 
    QgsProject,
    QgsRectangle,
    QgsLayoutExporter,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    NULL,
)
from qgis.PyQt.QtWidgets import QFileDialog, QApplication
#from PyQt5.QtWidgets import QFileDialog, QApplication

# ============================================================
# Inställningar
# ============================================================

GENERERA_KARTBILDER = True  # Sätt False om du inte vill generera kartbilder

# ============================================================
# Kontrollera QGIS-projekt och lager
# ============================================================

# Hämta aktuellt QGIS-projekt
project = QgsProject.instance()

qgis_version = Qgis.QGIS_VERSION


if project is None:
    raise RuntimeError("Kunde inte hämta QGIS-projektet.")

project_name = project.baseName()

beskrivning = (
    f'Denna sida innehåller export av platser från QGIS-projektet "{project_name}", '
    "inklusive fastighetsbeteckningar, koordinater och kartbilder. "
    "Syftet med exporten är att granska platserna, dess koordinater och fastighetsbeteckningar."
)
BAKGRUNDER = [
    ("Fastighet2024", "Fastighet 2024", "Fastighet 2024"),
    ("Ekonomisk1962", "Ekonomisk karta 1962", "Ekonomisk 1962"),
    (
        "Haradsekonomisk",
        "Häradsekonomisk karta",
        "Häradsekonomisk",
    ),
    ("Bykartor", "Bykartor", "Skifteskartor"),
]

# ============================================================
# Get version of the script
# ============================================================
def get_git_version():
    """Hämtar versionsinformation från Git."""

    script_path = globals().get("__file__")

    if not script_path:
        return "Okänd version"

    script_dir = Path(script_path).resolve().parent

    # Hitta Git, med reservsökväg för Windows
    git_exe = shutil.which("git")

    if not git_exe:
        git_exe = r"C:\Program Files\Git\cmd\git.exe"

    try:
        result = subprocess.run(
            [
                git_exe,
                "describe",
                "--tags",
                "--dirty",
                "--always"
            ],
            cwd=script_dir,
            capture_output=True,
            text=True,
            check=True,
            timeout=10
        )

        return result.stdout.strip() or "Okänd version"

    except (
        subprocess.CalledProcessError,
        FileNotFoundError,
        OSError,
        subprocess.TimeoutExpired
    ) as e:

        print(f"Fel vid hämtning av Git-version: {e}")
        return "Okänd version"


VERSION = get_git_version()

print(f"PyQGIS-skriptets version: {VERSION}")    


# ============================================================
# Fastighetsfält
# ============================================================

FALT_NUV_FAST = (
    "Fastighetsbeteckningar — Blad1_Nuv. Fast. Beteckning"
)

FALT_FAST_1951 = (
    "Fastighetsbeteckningar — Blad1_Fast. Beteckning 1951"
)


def formatera_faltvarde(varde):
    """
    Returnerar 'Saknas.' om värdet är NULL, None,
    tomt eller texten 'NULL'.
    Annars returneras värdet som text.
    """
    if varde is None or varde == NULL:
        return "Saknas."

    text = str(varde).strip()

    if not text or text.upper() == "NULL":
        return "Saknas."

    return text


def hamta_koordinater(punkt, transform_to_wgs84):
    """
    Hämtar SWEREF 99 TM och WGS84 från punktens geometri.
    """
    e = punkt.x()
    n = punkt.y()

    punkt_wgs84 = transform_to_wgs84.transform(punkt)

    lon_wgs = punkt_wgs84.x()
    lat_wgs = punkt_wgs84.y()

    return {
        "e": e,
        "n": n,
        "e_html": f"{e:.0f}",
        "n_html": f"{n:.0f}",
        "lat": lat_wgs,
        "lon": lon_wgs,
        "lat_html": f"{lat_wgs:.5f}",
        "lon_html": f"{lon_wgs:.5f}",
    }


def skapa_kartlankar(koord):
    """
    Skapar länkar till Min Karta, Kartbild
    och Google Maps.
    """

    minkarta_url = (
        "https://minkarta.lantmateriet.se/"
        f"?e={koord['e_html']}"
        f"&n={koord['n_html']}"
        "&z=12"
    )

    kartbild_url = (
        "https://kartbild.com/"
        f"?marker={koord['lat_html']},"
        f"{koord['lon_html']}"
        f"#17/"
        f"{koord['lat_html']}/"
        f"{koord['lon_html']}/"
        "0x200108"
    )

    google_url = (
        "https://www.google.com/maps?q="
        f"{koord['lat_html']},"
        f"{koord['lon_html']}"
    )

    return (
        minkarta_url,
        kartbild_url,
        google_url,
    )


def hamta_bakgrundsgrupper(rot, bakgrunder):
    """
    Hämtar och validerar kartbakgrundernas
    QGIS-grupper.
    """

    grupper = {}
    saknade = []

    for kartkod, gruppnamn, _ in bakgrunder:

        gruppnod = rot.findGroup(gruppnamn)

        if gruppnod is None:
            saknade.append(gruppnamn)
        else:
            grupper[kartkod] = gruppnod

    if saknade:
        raise RuntimeError(
            "Följande lagergrupper saknas "
            "i QGIS-projektet:\n"
            + "\n".join(
                f"- {namn}"
                for namn in saknade
            )
        )

    return grupper


def spara_gruppsynlighet(grupper):
    """
    Sparar kartgruppernas ursprungliga synlighet.
    """

    return {
        kartkod: gruppnod.itemVisibilityChecked()
        for kartkod, gruppnod in grupper.items()
    }


def visa_bakgrund(aktiv_kartkod, grupper):
    """
    Visar Fastighet 2024 som permanent bakgrund
    samt den valda kartbakgrunden ovanpå.
    """

    for kartkod, gruppnod in grupper.items():

        synlig = (
            kartkod == "Fastighet2024"
            or kartkod == aktiv_kartkod
        )

        gruppnod.setItemVisibilityChecked(
            synlig
        )


def aterstall_gruppsynlighet(
    grupper,
    ursprunglig_synlighet,
):
    """
    Återställer kartgruppernas ursprungliga synlighet.
    """

    for kartkod, gruppnod in grupper.items():

        gruppnod.setItemVisibilityChecked(
            ursprunglig_synlighet[kartkod]
        )


def exportera_kartbild(
    punkt,
    karta,
    layout,
    exporter,
    bildfil,
):
    """
    Exporterar ett 500 x 500 meter stort
    kartutsnitt till PNG.

    Lagret Platser ligger i EPSG:3006,
    där koordinatenheten är meter.
    """

    extent = QgsRectangle(
        punkt.x() - 250,
        punkt.y() - 250,
        punkt.x() + 250,
        punkt.y() + 250,
    )

    karta.zoomToExtent(extent)
    karta.refresh()

    layout.refresh()

    QApplication.processEvents()

    resultat = exporter.exportToImage(
        bildfil,
        QgsLayoutExporter.ImageExportSettings(),
    )

    if resultat != QgsLayoutExporter.Success:

        raise RuntimeError(
            "Kunde inte exportera kartbild:\n"
            f"{bildfil}\n"
            f"Felkod: {resultat}"
        )


def skriv_plats_html(
    f,
    dom_id,
    rubrik,
    typ,
    nuv_fast,
    fast_1951,
    sweref_text,
    wgs84_text,
    bildnamn,
    bakgrunder,
    minkarta_url,
    kartbild_url,
    google_url,
):
    """
    Skriver HTML för en plats med fyra
    valbara kartbilder.
    """

    rubrik_html = escape(str(rubrik))

    typ_html = (
        escape(str(typ))
        if typ
        else ""
    )

    nuv_fast_html = escape(str(nuv_fast))
    fast_1951_html = escape(str(fast_1951))

    sweref_html = escape(str(sweref_text))
    wgs84_html = escape(str(wgs84_text))

    forsta_kartkod = bakgrunder[0][0]

    forsta_bild = (
        f"bilder/{bildnamn}_"
        f"{forsta_kartkod}.png"
    )

    # --------------------------------------------------------
    # Platsens textinformation
    # --------------------------------------------------------

    f.write('<div class="plats">\n')

    f.write(
        f'<div class="rubrik">'
        f'{rubrik_html}'
        f'</div>\n'
    )

    # Boställetyp
    if typ_html:
        f.write(
            f'<div class="koordinat">'
            f'{typ_html}'
            f'</div>\n'
        )

    # Nuvarande fastighetsbeteckning
    f.write(
        f'<div class="koordinat">'
        f'Nuv. Fast. Beteckning: '
        f'{nuv_fast_html}'
        f'</div>\n'
    )

    # Fastighetsbeteckning 1951
    f.write(
        f'<div class="koordinat">'
        f'Fast. beteckning 1951: '
        f'{fast_1951_html}'
        f'</div>\n'
    )

    # Koordinater
    f.write(
        '<div class="koordinatrubrik">'
        'Koordinater:'
        '</div>\n'
    )

    f.write(
        f'<div class="koordinat">'
        f'{sweref_html}'
        f'</div>\n'
    )

    f.write(
        f'<div class="koordinat">'
        f'{wgs84_html}'
        f'</div>\n'
    )

    # --------------------------------------------------------
    # Knappar för kartval
    # --------------------------------------------------------

    f.write('<div class="flikar">\n')

    for index, (
        kartkod,
        _,
        knapptext,
    ) in enumerate(bakgrunder):

        aktiv_klass = (
            " active"
            if index == 0
            else ""
        )

        f.write(
            f'<button type="button" '
            f'class="kartknapp{aktiv_klass}" '
            f'onclick="visaBild('
            f'\'{dom_id}\','
            f'\'{bildnamn}\','
            f'\'{kartkod}\','
            f'this)">'
            f'{escape(knapptext)}'
            f'</button>\n'
        )

    f.write('</div>\n')

    # --------------------------------------------------------
    # Förvald kartbild
    # --------------------------------------------------------

    f.write(
        '<div class="kartbild">\n'
        f'<a id="link_{dom_id}" '
        f'href="{forsta_bild}" '
        f'target="_blank">\n'
        f'<img id="img_{dom_id}" '
        f'src="{forsta_bild}" '
        f'alt="{rubrik_html}">\n'
        '</a>\n'
        '</div>\n'
    )

    # --------------------------------------------------------
    # Externa kartlänkar
    # --------------------------------------------------------

    f.write(
        '<div class="lankar">'
        f'<a href="{minkarta_url}" '
        f'target="_blank">'
        'Min Karta'
        '</a>'
        f'<a href="{kartbild_url}" '
        f'target="_blank">'
        'Kartbild'
        '</a>'
        f'<a href="{google_url}" '
        f'target="_blank">'
        'Google Maps'
        '</a>'
        '</div>\n'
    )

    f.write('</div>\n')


def skapa_bynamn(bylittera, by_mapping):
    """
    Skapar visningstexten ByLittera - By.
    """

    bynamn = by_mapping.get(bylittera)

    if bynamn:
        return f"{bylittera} - {bynamn}"

    return bylittera


# ============================================================
# Hämta och validera lagret Platser
# ============================================================

lager_lista = project.mapLayersByName("Platser")

if not lager_lista:
    raise RuntimeError(
        "Lagret 'Platser' hittades inte."
    )

layer = lager_lista[0]


# ============================================================
# Kontrollera att fastighetsfälten finns
# ============================================================

faltnamn = [field.name() for field in layer.fields()]

if FALT_NUV_FAST not in faltnamn:
    raise RuntimeError(
        "Fältet för nuvarande fastighetsbeteckning "
        "hittades inte i lagret 'Platser':\n"
        f"{FALT_NUV_FAST}"
    )

if FALT_FAST_1951 not in faltnamn:
    raise RuntimeError(
        "Fältet för fastighetsbeteckning 1951 "
        "hittades inte i lagret 'Platser':\n"
        f"{FALT_FAST_1951}\n\n"
        "Kontrollera det exakta fältnamnet i "
        "QGIS attributtabell."
    )


# ============================================================
# Kontrollera koordinatsystem
# ============================================================

if layer.crs().authid() != "EPSG:3006":

    raise RuntimeError(
        "Lagret 'Platser' måste använda "
        "SWEREF 99 TM (EPSG:3006).\n"
        f"Aktuellt CRS är "
        f"{layer.crs().authid()}."
    )


# ============================================================
# Hämta och validera bymappningslagret
# ============================================================

bylager_lista = (
    project.mapLayersByName(
        "littera-by-färg-mappning"
    )
)

if not bylager_lista:

    raise RuntimeError(
        "Lagret 'littera-by-färg-mappning' "
        "hittades inte."
    )

bylager = bylager_lista[0]

by_mapping = {
    feature["ByLittera"]: feature["By"]
    for feature in bylager.getFeatures()
    if feature["ByLittera"]
}


# ============================================================
# Koordinattransformation till WGS84
# ============================================================

timestamp = datetime.now()

wgs84_crs = QgsCoordinateReferenceSystem(
    "EPSG:4326"
)

transform_to_wgs84 = QgsCoordinateTransform(
    layer.crs(),
    wgs84_crs,
    QgsProject.instance(),
)


# ============================================================
# Välj exportkatalog
# ============================================================

bas_katalog = QFileDialog.getExistingDirectory(
    None,
    "Välj katalog för export",
)

if not bas_katalog:
    raise Exception(
        "Ingen katalog vald"
    )


# ============================================================
# Skapa exportkatalog
# ============================================================

export_namn = (
    f"Platser_"
    f"{timestamp:%Y%m%d_%H%M%S}"
)

export_mapp = os.path.join(
    bas_katalog,
    export_namn,
)

bild_mapp = os.path.join(
    export_mapp,
    "bilder",
)

os.makedirs(
    bild_mapp,
    exist_ok=True,
)

html_fil = os.path.join(
    export_mapp,
    f"{export_namn}.html",
)


# ============================================================
# Sortera platser
# ============================================================

features = sorted(
    layer.getFeatures(),
    key=lambda feature: (
        feature["ByLittera"] or "",
        int(feature["Nummer"] or 0),
        feature["Postfix"] or "",
    ),
)


# ============================================================
# Hämta använda byar via bymappningen
# ============================================================

anvanda_byar = {
    feature["ByLittera"]
    for feature in features
    if feature["ByLittera"]
}

byar = sorted(
    bylittera
    for bylittera in anvanda_byar
    if bylittera in by_mapping
)


# ============================================================
# Hämta och validera layout
# ============================================================

layout_manager = project.layoutManager()

if layout_manager is None:
    raise RuntimeError("Kunde inte hämta QGIS layouthanterare.")

layout = layout_manager.layoutByName("Platskarta")

if layout is None:

    raise RuntimeError(
        "Layouten 'Platskarta' "
        "hittades inte."
    )

karta = layout.itemById("Karta")

if karta is None:

    raise RuntimeError(
        "Kartobjektet 'Karta' "
        "hittades inte i layouten "
        "'Platskarta'."
    )

exporter = QgsLayoutExporter(layout)


# ============================================================
# Hämta kartbakgrundernas grupper
# ============================================================

rot = project.layerTreeRoot()

grupper = hamta_bakgrundsgrupper(
    rot,
    BAKGRUNDER,
)

ursprunglig_synlighet = (
    spara_gruppsynlighet(grupper)
)


# ============================================================
# Skapa HTML och exportera kartbilder
# ============================================================

try:

    with open(
        html_fil,
        "w",
        encoding="utf-8",
    ) as f:

        f.write("""<!DOCTYPE html>
<html lang="sv">
<head>
<meta charset="utf-8">
<title>Platser</title>

<style>

body {
    font-family: Arial, Helvetica, sans-serif;
    margin: 30px;
    max-width: 1200px;
}

.index {
    position: sticky;
    top: 0;
    background: white;
    padding: 10px;
    border-bottom: 2px solid #888888;
    z-index: 1000;
}

.index a {
    margin-right: 15px;
    font-weight: bold;
    text-decoration: none;
}

.index a:hover {
    text-decoration: underline;
}

.beskrivning {
    margin-top: 12px;
    margin-bottom: 20px;
    line-height: 1.5;
}

.meta {
    margin-top: 20px;
    margin-bottom: 25px;
    color: #666666;
}

.byrubrik {
    scroll-margin-top: 70px;
    font-size: 1.6em;
    font-weight: bold;
    color: #003366;
    border-bottom: 2px solid #003366;
    margin-top: 35px;
    margin-bottom: 20px;
}

.plats {
    margin-bottom: 25px;
    padding-bottom: 15px;
    border-bottom: 1px solid #dddddd;
}

.rubrik {
    font-size: 1.15em;
    font-weight: bold;
    margin-bottom: 5px;
}

.koordinat {
    margin-top: 3px;
}

.koordinatrubrik {
    margin-top: 3px;
}

.flikar {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
    margin-top: 12px;
    margin-bottom: 0;
    align-items: flex-end;
}

.kartknapp {
    padding: 7px 12px;
    border: 1px solid #999999;
    border-bottom: none;
    border-radius: 5px 5px 0 0;
    background: #e8e8e8;
    color: #333333;
    cursor: pointer;
    margin: 0;
}

.kartknapp:hover {
    background: #d8d8d8;
}

.kartknapp.active {
    background: white;
    color: #003366;
    font-weight: bold;
    border-color: #999999;
    position: relative;
    z-index: 2;
    margin-bottom: -1px;
    padding-bottom: 8px;
}

.kartbild {
    margin-top: 0;
    margin-bottom: 12px;
}

.kartbild img {
    display: block;
    width: 100%;
    max-width: 600px;
    height: auto;
    border: 1px solid #999999;
}

.lankar {
    margin-top: 8px;
}

.lankar a {
    margin-right: 20px;
}

</style>

<script>

function visaBild(
    domId,
    bildnamn,
    karttyp,
    knapp
) {

    const bild = document.getElementById(
        "img_" + domId
    );

    const lank = document.getElementById(
        "link_" + domId
    );

    const bildfil =
        "bilder/"
        + bildnamn
        + "_"
        + karttyp
        + ".png";

    bild.src = bildfil;
    lank.href = bildfil;

    const knappar =
        knapp.parentElement.querySelectorAll(
            ".kartknapp"
        );

    knappar.forEach(
        function(element) {
            element.classList.remove(
                "active"
            );
        }
    );

    knapp.classList.add(
        "active"
    );
}

</script>

</head>
<body>
""")

        # ====================================================
        # Index
        # ====================================================

        f.write(
            '<div class="index">\n'
        )

        for by in byar:

            by_id = escape(str(by))

            by_text = escape(
                skapa_bynamn(
                    by,
                    by_mapping,
                )
            )

            f.write(
                f'<a href="#{by_id}">'
                f'{by_id}'
                f'</a>\n'
            )

        f.write('</div>\n')


        # ====================================================
        # Sidhuvud
        # ====================================================

        f.write(
            '<h1>Platser i Fotskäl</h1>\n'
        )

        f.write(
           '<div class="beskrivning">'
            f'<p>{escape(beskrivning)}</p>'
            '</div>\n'
        )

        f.write(
            '<div class="meta">'
            f'Exporterad '
            f'{timestamp:%Y-%m-%d %H:%M:%S}'
            '<br>'
            'Antal platser: '
            f'{len(features)}'
            '<br>'
            'Antal kartbilder: '
            f'{len(features) * len(BAKGRUNDER)}'
            '</div>\n'
        )

        aktuell_by = None


        # ====================================================
        # Export av varje plats
        # ====================================================

        for feature in features:

            by = (
                feature["ByLittera"]
                or ""
            )

            if by != aktuell_by:

                by_id = escape(str(by))

                by_text = escape(
                    skapa_bynamn(
                        by,
                        by_mapping,
                    )
                )

                f.write(
                    f'<div id="{by_id}" '
                    f'class="byrubrik">'
                    f'{by_text}'
                    f'</div>\n'
                )

                aktuell_by = by


            # ------------------------------------------------
            # Platsinformation
            # ------------------------------------------------

            littera = (
                feature["Littera"]
                or ""
            )

            namn = (
                feature["Namn"]
                or ""
            )

            typ = (
                feature["Typ"]
                or ""
            )

            # ------------------------------------------------
            # Fastighetsbeteckningar
            # ------------------------------------------------

            nuv_fast = formatera_faltvarde(
                feature[FALT_NUV_FAST]
            )

            fast_1951 = formatera_faltvarde(
                feature[FALT_FAST_1951]
            )

            rubrik = littera

            if namn:
                rubrik += f" {namn}"


            # ------------------------------------------------
            # Validera geometri
            # ------------------------------------------------

            geometry = feature.geometry()

            if (
                geometry.isNull()
                or geometry.isEmpty()
            ):

                raise ValueError(
                    "Platsen saknar "
                    "giltig geometri: "
                    f"{littera}"
                )

            punkt = geometry.asPoint()


            # ------------------------------------------------
            # Beräkna koordinater
            # ------------------------------------------------

            koord = hamta_koordinater(
                punkt,
                transform_to_wgs84,
            )

            sweref_text = (
                "SWEREF 99 TM "
                f"N {koord['n_html']}, "
                f"E {koord['e_html']}"
            )

            wgs84_text = (
                "WGS84 "
                f"{koord['lat_html']}, "
                f"{koord['lon_html']}"
            )


            # ------------------------------------------------
            # Bildnamn
            # ------------------------------------------------

            bildnamn = littera.replace(
                " ",
                "_",
            )


            # ------------------------------------------------
            # Exportera fyra kartbilder
            # ------------------------------------------------
            if GENERERA_KARTBILDER:

                for (
                    kartkod,
                    _,
                    _,
                ) in BAKGRUNDER:

                    visa_bakgrund(
                        kartkod,
                        grupper,
                    )

                    bildfil = os.path.join(
                        bild_mapp,
                        f"{bildnamn}_"
                        f"{kartkod}.png",
                    )

                    exportera_kartbild(
                        punkt,
                        karta,
                        layout,
                        exporter,
                        bildfil,
                    )


            # ------------------------------------------------
            # Skapa externa kartlänkar
            # ------------------------------------------------

            (
                minkarta_url,
                kartbild_url,
                google_url,
            ) = skapa_kartlankar(koord)



            # ------------------------------------------------
            # Unikt ID för HTML-element
            # ------------------------------------------------

            dom_id = (
                f"plats_{feature.id()}"
            )


            # -----------------------------------------------
            # Skriv platsens HTML
            # ------------------------------------------------

            skriv_plats_html(
                f,
                dom_id,
                rubrik,
                typ,
                nuv_fast,
                fast_1951,
                sweref_text,
                wgs84_text,
                bildnamn,
                BAKGRUNDER,
                minkarta_url,
                kartbild_url,
                google_url,
            )


        # ====================================================
        # Sidfot med tidsstämpel och versioner på QGIS och pyqgis-skript
        # ====================================================
        script_path = globals().get("__file__")

        if script_path:
            script_name = Path(script_path).name
        else:
            script_name = "Okänt skript"
            
        f.write(
            '<div class="meta">'
            f'Exporterad '
            f'{timestamp:%Y-%m-%d %H:%M:%S}'
            '<br>'
            f'QGIS-version: {escape(qgis_version)}'
            '<br>'
            f'{script_name}-version: {escape(VERSION)}'
            '<br>'
            '</div>\n'
        )

        # ====================================================
        # Avsluta HTML
        # ====================================================
        f.write("""
</body>
</html>
""")


# ============================================================
# Återställ QGIS-projektet även vid fel
# ============================================================

finally:

    aterstall_gruppsynlighet(
        grupper,
        ursprunglig_synlighet,
    )

    karta.refresh()

    layout.refresh()

    QApplication.processEvents()


# ============================================================
# Klar
# ============================================================

print(
    f"Export klar: {html_fil}"
)

print(
    f"Antal platser: {len(features)}"
)

print(
    "Antal kartbilder: "
    f"{len(features) * len(BAKGRUNDER)}"
)

os.startfile(
    html_fil
)