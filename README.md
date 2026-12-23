# PlatserExport2HTML

Pyqgis script för att skapa html-fil med lista över alla "Platser" från Fotskäls-kartan i QGIS. 

Skriptet är avsett att köras inifrån QGIS, eftersom det läser det öppna projektet, dess lager och kartlayout. Det hämtar platsdata, skapar en HTML-sida med en sektion per plats och kan även exportera kartbilder som PNG.

## Huvudfunktionerna
- **formatera_faltvarde** gör fastighetsvärden visningsbara: NULL, None och tomma värden blir Saknas..
- **hamta_koordinater** läser punktens koordinater i SWEREF 99 TM och transformerar dem till WGS84.
- **skapa_kartlankar** bygger länkar till Min Karta, Kartbild och Google Maps.
- **hamta_bakgrundsgrupper**, **visa_bakgrund** och **aterstall_gruppsynlighet** hanterar kartbakgrundernas QGIS-grupper och synlighet.
- **exportera_kartbild** zoomar till ett område på 500 × 500 meter runt platsen och exporterar QGIS-layouten som PNG.
- **skriv_plats_html** skriver en plats HTML: rubrik, typ, fastighetsbeteckningar, koordinater, kartknappar, bild och externa länkar.
- **skapa_bynamn** kombinerar byns littera och namn när det finns en mappning.

## Så hämtas data från QGIS
1. Skriptet hämtar det öppna projektet via QgsProject.instance() och letar efter lagret Platser. Det kontrollerar att de två fastighetsfälten finns och att lagret använder EPSG:3006.
2. Det hämtar lagret littera-by-färg-mappning och bygger en uppslagstabell från ByLittera till By.
3. Alla objekt från Platser hämtas med layer.getFeatures() och sorteras efter by, nummer och postfix.
4. För varje objekt hämtas attribut som littera, namn, typ och fastighetsbeteckningar. Geometrin kontrolleras och läses som en punkt. Koordinaterna räknas sedan om från EPSG:3006 till WGS84.

## Så byggs exporten
Skriptet ber användaren välja en exportkatalog och skapar en tidsstämplad undermapp med en bilder-mapp och en HTML-fil. HTML-filen skrivs i UTF-8 och innehåller sidans CSS, JavaScript, index över byar, exportdatum, versionsnummer och antal platser. Därefter anropas **skriv_plats_html** för varje plats. HTML- och attributtext HTML-escapas innan den skrivs ut.

Generering av kartbilder kan stängas av genom att sätta variabeln GENERERA_KARTBILDER till False. HTML-koden innehåller ändå bildreferenser och kartknappar. Om bilderna inte redan finns i den exporterade bilder-mappen kan de därför saknas i sidan. Om bildgenereringen aktiveras exporteras en PNG per plats och kartbakgrund.

Till sist återställer finally-blocket kartgruppernas ursprungliga synlighet även om exporten misslyckas. Skriptet skriver ut exportresultatet och öppnar HTML-filen.
