# Benidorm flyover

Fly, walk, drive or motor-paraglide through the real Benidorm in the browser: https://benidorm.wbg.gg

**Real:** 1 m terrain, 25 cm aerial photos (summer 2024), the outlines and storeys of 7,500 buildings from the cadastre with laser-measured heights where the 2016 survey has them,
about 420,000 trees, parked cars, 1,183 beach umbrellas read off the photo, street lamps, pools, garden walls, bridges.
**Generated:** facades, balconies, windows, tree shapes, car models, waves and close-up ground texture.

The `gh-pages` branch is the site itself. This branch holds the page source (`web/`) and the data pipeline (`tools/`).

## Controls

Starts with the motor paraglider: `W` climb, `S` descend, `A`/`D` turn, `Space` brake to land. `V` drive, `F` walk or free flight, `P` paraglider, `C` pilot, driver or chase view, `1`-`4` weather, `G` graphics quality, `M` sound, `H` hide display. Phones get touch controls.

## Rebuild the data

Needs Python with rasterio, numpy, pillow, scipy, shapely, mapbox-earcut, lxml and numba, and about 12 GB of free RAM.

    cd tools/benidorm; WORK=/some/folder; mkdir -p $WORK/raw $WORK/data/b
    python -I download.py $WORK/raw            # survey sheets, resumable
    # cadastre: INSPIRE "Buildings" GML of the municipalities around Benidorm (catastro.hacienda.gob.es), unzipped into $WORK/cat/x
    python -I far.py $WORK                     # surroundings
    curl --data-urlencode data@osm.ql https://overpass-api.de/api/interpreter -o $WORK/osm.json
    python -I prep.py $WORK                    # everything onto one 1 m grid
    python -I buildings.py $WORK               # merged outlines and heights
    python -I lean.py $WORK                    # where the camera flew, from how the towers lean in the photo
    python -I terrain.py $WORK $WORK/data all  # heights, trees, cars, shadows, straightened photo
    python -I buildings.py $WORK $WORK/data/b
    python -I umbrellas.py $WORK $WORK/data
    python -I ../materials.py $WORK/data benidorm
    python -I pack.py $WORK/data ../../web/data   # compact copy, under the 1 GB limit of GitHub Pages
    cd ../../web && python -m http.server 8000

## Sources

- Terrain, surface model, aerial photos: Institut Cartogràfic Valencià, Generalitat, CC BY 4.0, modified
- Building outlines and storeys: Dirección General del Catastro (INSPIRE), modified
- Streets, water, land use, trees, lamps, walls: © OpenStreetMap contributors, ODbL
- Surroundings: Instituto Geográfico Nacional (MDT, CC BY 4.0); contains modified Copernicus Sentinel data 2025
- Material scans: Poly Haven, CC0
- three.js, MIT
