# CheeseMapper website

Static site for [CheeseMapper](https://github.com/thomascuriger/cheese-mapper), served by GitHub Pages at
<https://cheese-mapper.github.io/>. Plain HTML and CSS, no build step: edit, commit, push to `main`.

Preview locally: `python -m http.server 8000`, then open <http://localhost:8000>.

The screenshot in `assets/` comes from OpenOrienteering Mapper (GPLv3, see `LICENSE`).

The maps are fictional and generated (Python with numpy, shapely, contourpy):
`python tools/town.py assets/town-map.svg` and `python tools/cheese.py assets/cheese.svg`.

The Rubik font is under the SIL Open Font License (`assets/rubik-LICENSE.txt`).
