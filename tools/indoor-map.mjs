// Draws the plans of a surveyed building as SVG:
//   node tools/indoor-map.mjs <cheese-mapper-indoor-gen-cli> <building> assets/indoor-map.svg
// The building comes from `node test/school.ts <building>` and `node src/cli.ts map <building>` in that repository.
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [cli, building, target] = process.argv.slice(2);
const load = file => import(pathToFileURL(join(resolve(cli), 'src', file)).href);
const { layOut } = await load('draw.ts'), { linkFloors } = await load('stairs.ts'), { bounds } = await load('geometry.ts');

const dir = join(building, '_karte', 'plans');
const floors = readdirSync(dir).map(f => ({ name: f, level: Number(f.match(/-?\d+/)[0]), plan: JSON.parse(readFileSync(join(dir, f), 'utf8')) }));
const objects = layOut(linkFloors(floors)).flatMap(p => p.objects);

// Fill, stroke, stroke width in metres
const INK = '#17231d', STYLE = {
	1203: ['#fff'], 1222: ['#f2bfff'], 521: ['#999'], 1206: ['#e8483f'], 1207: ['#4a94dc'], '1207.100': ['none', '#fff', 0.28],
	1102: ['none', INK, 0.55], 1103: ['none', INK, 0.28], 1105: ['none', '#888', 0.2], 518: ['none', INK, 0.16], 516: ['none', INK, 0.1], 1784: ['none', '#4a94dc', 0.8],
	'1401.100': ['#cbeec0', INK, 0.08], '1402.1': ['#d0d0d0', INK, 0.08], '1403.1': ['#3fa99a', INK, 0.08],
};
const POINT = {
	1109: '<path d="M-.25-.25h.5v.5h-.5z" fill="#17231d"/>', 1107: '<circle r=".25" fill="#17231d"/>',
	417: '<circle r=".33" fill="none" stroke="#2f9e44" stroke-width=".18"/>', 418: '<circle r=".25" fill="none" stroke="#2f9e44" stroke-width=".16"/>',
	1302: '<path d="M-.3-.35L0 .35L.3-.35" fill="none" stroke="#1fa2d6" stroke-width=".16"/>',
	1304: '<path d="M-.3-.2A.3.35 0 0 0 .3-.2" fill="none" stroke="#1fa2d6" stroke-width=".16"/>',
};
const TEXT = { 1221: ['#a32ad0', 2.4], 1782: ['#4a94dc', 5.5] };

const b = bounds(objects.flatMap(o => o.text === undefined ? o.pts : [-1, 1].map(s => [o.pts[0][0], o.pts[0][1] + s * TEXT[o.code][1] / 2]))), pad = 1, k = 700 / (b.maxX - b.minX + 2 * pad);
const n = v => Number(v.toFixed(1)), x = v => n((v - b.minX + pad) * k), y = v => n((b.maxY + pad - v) * k);
const body = objects.map(o => {
	const [px, py] = [x(o.pts[0][0]), y(o.pts[0][1])];
	if (o.text !== undefined) {
		const [fill, size] = TEXT[o.code];
		return `<text x="${px}" y="${n(py + size * k * 0.36)}" font-size="${n(size * k)}" fill="${fill}" stroke="#fff" stroke-width="3" paint-order="stroke">${o.text}</text>`;
	}
	if (POINT[o.code]) return `<g transform="translate(${px} ${py})rotate(${n(-(o.rotation ?? 0))})scale(${n(k)})">${POINT[o.code]}</g>`;
	if (!STYLE[o.code]) throw new Error(`No style for symbol ${o.code}`);
	const [fill, stroke, width] = STYLE[o.code];
	return `<path d="M${o.pts.map(p => `${x(p[0])} ${y(p[1])}`).join('L')}${o.closed ? 'Z' : ''}" fill="${fill}"${stroke ? ` stroke="${stroke}" stroke-width="${n(width * k)}"` : ''}/>`;
});
const height = Math.ceil((b.maxY - b.minY + 2 * pad) * k);
writeFileSync(target, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 ${height}" font-family="Arial,sans-serif" font-weight="700" text-anchor="middle">\n${body.join('\n')}\n</svg>\n`);
console.log(`700 x ${height}`);
