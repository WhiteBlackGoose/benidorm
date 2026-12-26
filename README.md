# Benidorm flyover

Fly, walk, drive or motor-paraglide through the real Benidorm in the browser: https://benidorm.wbg.gg

**Real:** 1 m terrain, 25 cm aerial photos (summer 2024), the outlines and storeys of 7,500 buildings from the cadastre with laser-measured heights where the 2016 survey has them,
about 420,000 trees, parked cars, 1,183 beach umbrellas read off the photo, street lamps, pools, garden walls, bridges.
**Generated:** facades, balconies, windows, tree shapes, waves and close-up ground texture.

The `gh-pages` branch is the site itself. This branch holds the page source (`web/`) and the data pipeline (`tools/`).

## Controls

Starts with the motor paraglider: `W` climb, `S` descend, `A`/`D` turn, `Space` brake to land. `V` drive, `E` get into a parked car or out, `R` back on the wheels, `N` another car, `F` walk or free flight, `P` paraglider, `C` pilot, driver or chase view, `1`-`4` weather, `G` graphics quality, `M` sound, `H` hide display. Phones get touch controls.

## Cars

Seven models in four paints each stand where the survey photo shows a parked car, about 28,500 of them; each can be bumped, wrecked or driven away (`cars.js` physics and damage, `carlook.js` drawing).
Damage follows the change of speed in the blow and where it lands: dents, then loose or lost bumpers, doors, bonnet, boot, mirrors, glass, lamps and wheels, then smoke, fire and a dead engine.
`tools/cars` cuts the models into parts: `node decode.mjs FAHRPRAXIS OUT` (reads the edited models of the Fahrpraxis project), then `python -I build.py OUT web/.../data/cars`.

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
- Cars, edited and cut into parts, all [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): [Renault Logan](https://sketchfab.com/3d-models/renault-logan-2004-e4f9463f6e004b90bb977d12f6375b9c) by Denis Petrushin, [BMW E30](https://sketchfab.com/3d-models/low-poly-car-bmw-e30-1985-white-9dea494b447e442fafbddfc7eccbf158) by tedpermana, [Audi A4 Avant](https://sketchfab.com/3d-models/audi-a4-b55-avant-2f6aea1435bd4ad093146c019c8e0fb6) by Tomaso, [Mercedes E-Class](https://sketchfab.com/3d-models/mercedes-e-class-w212-119c5e10733142b197aa53b86f6aeb04) by Peter_D, [Smart fortwo](https://sketchfab.com/3d-models/smart-fortwo-w451-low-poly-model-25c6874d173a4f6ca63e150bbd505686) by Daniel Zhabotinsky, [Tesla Model 3](https://sketchfab.com/3d-models/tesla-m3-model-3a602469d7874d1397efa67182198705) by wintrez. Makes, logos and names belong to their owners, who have nothing to do with this project. The SUV is our own.
- three.js, MIT
