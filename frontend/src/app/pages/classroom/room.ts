// @ts-nocheck
import * as T from 'three';

import { CSS3DRenderer, CSS3DObject } from 'three/addons/renderers/CSS3DRenderer.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

export function classroom(stage, board, teacher) {
  const r = new T.WebGLRenderer({
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance',
  });
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(48, 1, 0.05, 40);
  const css = new CSS3DRenderer(),
    overlay = new T.Scene(),
    panel = new CSS3DObject(board);
  css.domElement.style.cssText = 'position:absolute;inset:0;pointer-events:none';
  stage.append(r.domElement, css.domElement);
  overlay.add(panel);
  panel.scale.setScalar(5.6 / 1800);
  panel.position.set(0.35, 1.96, 0.13);
  const person = new CSS3DObject(teacher);
  person.scale.setScalar(0.00355);
  person.position.set(-2.09, 1.23, 1.05);
  overlay.add(person);
  let seed = 200;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const v = (...a) => new T.Vector3(...a),
    pi = Math.PI;
  const mats = new Map(),
    pieces = [],
    unit = new T.BoxGeometry(),
    flat = new T.PlaneGeometry();
  function texture(w, h, paint) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    paint(c.getContext('2d'), w, h);
    const t = new T.CanvasTexture(c);
    t.colorSpace = T.SRGBColorSpace;
    t.anisotropy = 4;
    return t;
  }
  const basic = (map, o = {}) => new T.MeshBasicMaterial({ map, ...o });
  const lit = (map) => new T.MeshLambertMaterial({ map });
  function mat(m) {
    if (m.isMaterial) return m;
    if (!mats.has(m)) mats.set(m, new T.MeshLambertMaterial({ color: m }));
    return mats.get(m);
  }
  function obj(geo, m, x, y, z, w = 1, h = 1, d = 1) {
    const mesh = new T.Mesh(geo, mat(m));
    mesh.position.set(x, y, z);
    mesh.scale.set(w, h, d);
    pieces.push(mesh);
    return mesh;
  }
  const box = (m, x, y, z, w, h, d, rad = 0) =>
    rad ? obj(new RoundedBoxGeometry(w, h, d, 1, rad), m, x, y, z) : obj(unit, m, x, y, z, w, h, d);
  const plane = (m, x, y, z, w, h) => obj(flat, m, x, y, z, w, h);
  const cyl = (m, x, y, z, rad, h, bot = rad, n = 18) =>
    obj(new T.CylinderGeometry(rad, bot, h, n), m, x, y, z);
  const ball = (m, x, y, z, w, h, d) => obj(new T.SphereGeometry(1, 12, 9), m, x, y, z, w, h, d);
  function rod(m, a, b, rad) {
    const dir = b.clone().sub(a),
      c = a.clone().lerp(b, 0.5);
    const p = cyl(m, c.x, c.y, c.z, rad, dir.length(), rad, 9);
    p.quaternion.setFromUnitVectors(v(0, 1, 0), dir.normalize());
    return p;
  }
  function wood(a, b) {
    return lit(
      texture(1024, 256, (c, w, h) => {
        c.fillStyle = a;
        c.fillRect(0, 0, w, h);
        for (let i = 0; i < 950; i++) {
          let y = rand() * h;
          c.strokeStyle = i % 4 ? b : '#fff3cf';
          c.globalAlpha = rand() * 0.22;
          c.lineWidth = 0.3 + rand() * 2;
          c.beginPath();
          let x = rand() * 1500 - 500;
          c.moveTo(x, y);
          c.bezierCurveTo(x + 240, y - 4, x + 520, y + 5, x + 730, y + rand() * 6);
          c.stroke();
        }
      }),
    );
  }
  const oak = wood('#dca366', '#79411b'),
    walnut = wood('#9f5e34', '#612c17'),
    pale = wood('#f0c58d', '#b3814b');
  const steel = '#314847',
    cream = '#fff5d9',
    trim = '#596c60';
  const ao = basic(
    texture(256, 256, (c) => {
      const g = c.createRadialGradient(128, 128, 0, 128, 128, 128);
      g.addColorStop(0, '#291408a8');
      g.addColorStop(0.54, '#34241369');
      g.addColorStop(1, '#31261400');
      c.fillStyle = g;
      c.fillRect(0, 0, 256, 256);
    }),
    { transparent: true, depthWrite: false },
  );
  function shadow(x, y, z, w, d) {
    plane(ao, x, y + 0.003, z, w, d).rotation.x = -pi / 2;
  }
  const chalk = texture(2048, 800, (c, w, h) => {
    const g = c.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, '#235a4d');
    g.addColorStop(0.68, '#164c40');
    g.addColorStop(1, '#103c36');
    c.fillStyle = g;
    c.fillRect(0, 0, w, h);
    for (let i = 0; i < 550; i++) {
      c.fillStyle = 'rgba(235,255,249,.008)';
      c.beginPath();
      c.ellipse(
        rand() * w,
        rand() * h,
        100 + rand() * 300,
        6 + rand() * 25,
        rand() - 0.5,
        0,
        pi * 2,
      );
      c.fill();
    }
    let a = c.getImageData(0, 0, w, h);
    for (let i = 0; i < a.data.length; i += 4) {
      let d = rand() * 17 - 8;
      for (let k = 0; k < 3; k++) a.data[i + k] += d;
    }
    c.putImageData(a, 0, 0);
    c.shadowColor = '#041e1f';
    c.shadowBlur = 50;
    c.strokeStyle = '#0a2923';
    c.lineWidth = 16;
    c.strokeRect(0, 0, w, h);
    c.shadowBlur = 0;
    function line(col, ...pts) {
      for (let i = 0; i < 4; i++) {
        c.strokeStyle = col;
        c.globalAlpha = 0.27;
        c.lineWidth = 1 + rand() * 3;
        c.beginPath();
        for (let j = 0; j < pts.length; j += 2)
          c.lineTo(pts[j] + rand() * 4, pts[j + 1] + rand() * 4);
        c.stroke();
      }
    }
    const y = '#ffdc8d',
      s = '#f2fff6',
      blue = '#a0dde5';
    line(s, 160, 311, 160, 135, 385, 311, 160, 311);
    line(s, 160, 280, 192, 280, 192, 311);
    line(y, 342, 311, 344, 300, 350, 288, 359, 291);
    c.font = 'italic 36px Georgia';
    c.fillStyle = '#deeee4';
    c.globalAlpha = 0.85;
    c.fillText('a', 128, 241);
    c.fillText('b', 261, 353);
    c.fillText('c', 291, 214);
    line(s, 1670, 524, 1932, 524, 1911, 511);
    line(s, 1932, 524, 1911, 536);
    line(s, 1800, 662, 1800, 375, 1787, 393);
    line(s, 1800, 375, 1812, 393);
    let pts = [];
    for (let i = -110; i <= 110; i += 3) pts.push(1800 + i, 591 - i * i * 0.015);
    line(blue, ...pts);
    for (const [x, z] of [
      [408, 147],
      [1694, 204],
      [1575, 656],
      [314, 620],
      [1880, 158],
    ]) {
      let d = rand() * 14 + 10;
      line(
        y,
        x,
        z - d,
        x + 5,
        z - 5,
        x + d,
        z,
        x + 5,
        z + 4,
        x,
        z + d,
        x - 4,
        z + 5,
        x - d,
        z,
        x - 4,
        z - 4,
        x,
        z - d,
      );
    }
  });
  const sky = basic(
    texture(800, 640, (c, w, h) => {
      const g = c.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, '#88cff7');
      g.addColorStop(0.56, '#fdfbda');
      g.addColorStop(1, '#a1c989');
      c.fillStyle = g;
      c.fillRect(0, 0, w, h);
      for (let i = 0; i < 200; i++) {
        let x = rand() * w,
          y = rand() * 250 + 285 + 55 * Math.sin(x / 80);
        for (let j = 0; j < 40; j++) {
          c.fillStyle = ['#a4c677', '#a8c894', '#d4de79', '#6ca687', '#f6ed9d'][
            Math.floor(rand() * 5)
          ];
          c.globalAlpha = 0.34;
          c.beginPath();
          c.arc(x + rand() * 60, y + rand() * 80, rand() * 22, 0, pi * 2);
          c.fill();
        }
      }
    }),
  );
  const sun = basic(null, {
    transparent: true,
    color: '#ffe5a0',
    opacity: 0.22,
    depthWrite: false,
  });
  // Warm walls, wainscoting, acoustic ceiling, timber floor.
  box('#f7e5c8', 0, 2, -0.06, 10, 4, 0.12);
  box('#92b0a4', 0, 0.49, 0.005, 10, 0.98, 0.03);
  box('#ac7750', 0, 0.94, 0.038, 10, 0.06, 0.06);
  box(walnut, 0, 0.08, 0.03, 10, 0.16, 0.06);
  box('#fff9ed', 0, 4, 5, 10, 0.07, 10);
  box('#f0dcbc', 5, 2, 5, 0.1, 4, 10);
  box('#a1b5a5', 4.95, 0.46, 5, 0.05, 0.92, 10);
  box(cream, -5, 2, 5, 0.1, 4, 10);
  for (let i = 0; i < 51; i++)
    for (let j = 0; j < 6; j++) {
      box(
        [pale, oak, oak, pale, oak][Math.floor(rand() * 5)],
        -5 + 2 * j + (i % 2),
        -0.03,
        0.1 + i * 0.2,
        1.995,
        0.058,
        0.198,
      );
    }
  for (let i = 0; i < 5; i++) {
    box(cream, 0, 3.93, i * 2 + 0.05, 10, 0.12, 0.1);
    for (let x of [-2.3, 2.3]) {
      box('#b3b9b4', x, 3.85, 1 + i * 2, 2.1, 0.095, 0.42);
      box(new T.MeshBasicMaterial({ color: '#fffef1' }), x, 3.785, 1 + i * 2, 2, 0.05, 0.36);
    }
  }
  for (let i = 0; i < 4; i++) {
    let z = 1.45 + i * 2.26;
    plane(sky, -4.89, 2.25, z, 2.18, 2.78).rotation.y = pi / 2;
    for (let dz of [-1.08, 0, 1.08]) box(cream, -4.83, 2.25, z + dz, 0.15, 2.84, 0.065);
    for (let y of [0.87, 2.92, 3.64]) box(cream, -4.83, y, z, 0.18, 0.075, 2.21);
    box(oak, -4.75, 0.85, z, 0.38, 0.085, 2.28);
    for (let k = 0; k < 4; k++)
      box('#e9d8b8', -4.71, 3.64 - k * 0.057, z, 0.19, 0.031, 2.15).rotation.z = 0.25;
    for (let j = 0; j < 2; j++) {
      let patch = plane(sun, -2, 0.014, z + j * 0.97, 6, 0.88);
      patch.rotation.x = -pi / 2;
      patch.rotation.z = -0.24;
    }
  }
  // Board, tray and worn chalk
  box(walnut, 0.35, 1.96, 0.056, 5.94, 2.39, 0.102, 0.035);
  box(pale, 0.35, 1.96, 0.086, 5.86, 2.32, 0.07, 0.02);
  plane(basic(chalk), 0.35, 1.96, 0.125, 5.73, 2.2);
  box(oak, 0.35, 0.82, 0.19, 5.99, 0.065, 0.28, 0.016);
  box(walnut, 0.35, 0.852, 0.32, 5.98, 0.035, 0.03);
  for (let x of [-1.1, -0.94, 1.8, 1.94])
    cyl(x === -0.94 ? '#ffd460' : cream, x, 0.879, 0.228, 0.014, 0.12).rotation.z = pi / 2;
  box('#182f38', 2.72, 0.885, 0.19, 0.33, 0.056, 0.13, 0.012);
  box(walnut, 2.72, 0.931, 0.19, 0.35, 0.044, 0.14, 0.01);
  box(oak, 0, 0.077, 0.94, 8.15, 0.15, 1.85, 0.02);
  box(walnut, 0, 0.044, 1.86, 8.13, 0.07, 0.04);
  shadow(-2.16, 0.153, 1.13, 1.44, 0.64);
  shadow(-2.22, 0.154, 1.12, 0.82, 0.37);
  // Clock and educational poster
  const clock = texture(500, 500, (c) => {
    c.fillStyle = '#fffbeb';
    c.fillRect(0, 0, 500, 500);
    c.translate(250, 250);
    c.fillStyle = '#213d38';
    for (let i = 0; i < 60; i++) {
      c.fillRect(-3, 202, 6, i % 5 ? 9 : 30);
      c.rotate(pi / 30);
    }
    for (let [angle, l] of [
      [-1.07, 123],
      [0.98, 176],
    ]) {
      c.save();
      c.rotate(angle);
      c.fillRect(-8, -l, 16, l + 15);
      c.restore();
    }
    c.fillStyle = '#d96b44';
    c.beginPath();
    c.arc(0, 0, 16, 0, 7);
    c.fill();
  });
  cyl(steel, 3.99, 3.19, 0.1, 0.316, 0.12, 0.316, 64).rotation.x = pi / 2;
  obj(new T.CircleGeometry(0.277, 64), basic(clock), 3.99, 3.19, 0.165);
  function poster(x, y, z, side, n) {
    const paper = texture(440, 560, (c) => {
      c.fillStyle = ['#ffecd0', '#f6d481', '#f5f3de'][n];
      c.fillRect(0, 0, 440, 560);
      c.strokeStyle = '#214849';
      c.lineWidth = 7;
      c.fillStyle = '#244e50';
      c.font = 'bold 33px Georgia';
      c.textAlign = 'center';
      c.fillText(['GÉOMÉTRIE', 'ALGÈBRE', 'LES ANGLES'][n], 220, 72);
      c.fillStyle = '#da7953';
      c.beginPath();
      c.arc(187, 260, 111, 0, 7);
      c.fill();
      c.fillStyle = '#3a7e79ba';
      c.fillRect(137, 225, 192, 187);
      c.beginPath();
      c.moveTo(55, 392);
      c.lineTo(223, 120);
      c.lineTo(374, 392);
      c.closePath();
      c.stroke();
      c.font = 'italic 43px Georgia';
      c.fillStyle = '#254344';
      c.fillText(['a² + b² = c²', '(a + b)²', '180°'][n], 220, 504);
    });
    plane(basic(paper), x, y, z, 0.81, 1.04).rotation.y = side;
  }
  poster(-3.75, 2.43, 0.04, 0, 0);
  poster(4.89, 2.34, 1.61, -pi / 2, 1);
  poster(4.89, 2.34, 2.68, -pi / 2, 2);
  const colors = ['#425b73', '#b55f3d', '#4b8576', '#efbe5a', '#95372c', '#faf1cf', '#637d9e'];
  function books(x, y, z, n) {
    for (let i = 0; i < n; i++) {
      let h = 0.205 + rand() * 0.148,
        m = colors[Math.floor(rand() * 7)];
      box(m, x + i * 0.064, y + h / 2, z, 0.061, h, 0.235, 0.004);
      box(cream, x + i * 0.064, y + 0.052, z + 0.12, 0.054, 0.009, 0.003);
    }
  }
  function plant(x, y, z, s) {
    cyl('#bc6746', x, y + 0.18 * s, z, 0.21 * s, 0.36 * s, 0.14 * s);
    cyl('#dd9062', x, y + 0.332 * s, z, 0.225 * s, 0.08 * s);
    cyl('#563d2e', x, y + 0.374 * s, z, 0.195 * s, 0.02 * s);
    for (let i = 0; i < 26; i++) {
      let a = rand() * 6.28,
        b = rand() * 0.47,
        h = rand() * 0.56 + 0.34 - b * 0.44;
      let p = v(x, y + 0.37 * s, z),
        q = v(x + Math.cos(a) * s * b, y + (0.37 + h) * s, z + Math.sin(a) * s * b * 0.7);
      rod('#497044', p, q, 0.007 * s);
      let leaf = ball(
        ['#588234', '#2a6844', '#728c40', '#366b3a'][i % 4],
        q.x,
        q.y,
        q.z,
        0.088 * s,
        0.23 * s,
        0.046 * s,
      );
      leaf.quaternion.setFromUnitVectors(v(0, 1, 0), q.sub(p).normalize());
    }
  }
  box(walnut, 4.02, 0.735, 0.16, 1.61, 1.46, 0.12);
  for (let x of [3.22, 4.82, 4.02]) box(oak, x, 0.735, 0.45, 0.066, 1.47, 0.6);
  for (let y of [0.16, 0.59, 1.01, 1.45]) box(oak, 4.02, y, 0.45, 1.69, 0.063, 0.65);
  for (let y of [0.195, 0.625, 1.045])
    for (let x of [3.31, 4.11]) books(x, y, 0.56, 6 + Math.floor(rand() * 5));
  plant(4.37, 1.5, 0.43, 0.81);
  plant(-4.31, 0.01, 1.12, 1.33);
  // Teacher's desk, books and pencil cup
  function stack(x, y, z, n) {
    for (let i = 0; i < n; i++) {
      let a = (rand() - 0.5) * 0.28;
      box(colors[(i + 1) % 7], x, y + 0.036 + i * 0.072, z, 0.43, 0.071, 0.3, 0.007).rotation.y = a;
      box('#fff0cd', x, y + 0.036 + i * 0.072, z + 0.005, 0.422, 0.047, 0.305).rotation.y = a;
    }
  }
  box(walnut, -3.5, 0.54, 1.3, 1.45, 0.75, 0.68);
  box(oak, -3.5, 0.56, 1.651, 1.32, 0.57, 0.03);
  box(oak, -3.5, 0.92, 1.3, 1.7, 0.094, 0.85, 0.02);
  stack(-3.72, 0.97, 1.32, 3);
  cyl(steel, -3.1, 1.086, 1.32, 0.083, 0.24);
  for (let i = 0; i < 6; i++)
    rod(
      colors[i],
      v(-3.1, 1.07, 1.32),
      v(-3.18 + rand() * 0.16, 1.32 + rand() * 0.15, 1.31),
      0.012,
    );
  const paper = lit(
    texture(512, 384, (c, w, h) => {
      c.fillStyle = '#fffbeb';
      c.fillRect(0, 0, w, h);
      c.fillStyle = '#97b5ca';
      for (let i = 1; i < 18; i++) c.fillRect(0, i * 22, w, 1);
      c.fillStyle = '#c4846c';
      c.fillRect(56, 0, 2, h);
      c.fillStyle = '#e1d4c0';
      c.fillRect(254, 0, 4, h);
    }),
  );
  // Physical desks correspond to the seating map.
  for (let row = 0; row < 3; row++)
    for (let col = -2; col <= 2; col++) {
      let x = col * 1.93,
        z = 3.52 + row * 1.88;
      box(oak, x, 0.749, z, 1.56, 0.084, 0.84, 0.032);
      box(walnut, x, 0.698, z, 1.475, 0.052, 0.708, 0.018);
      box(oak, x, 0.57, z - 0.323, 1.42, 0.246, 0.038);
      for (let dx of [-0.65, 0.65])
        for (let dz of [-0.278, 0.278]) {
          cyl(steel, x + dx, 0.357, z + dz, 0.028, 0.696);
          cyl('#152626', x + dx, 0.044, z + dz, 0.034, 0.075);
        }
      shadow(x, 0.02, z, 2.17, 1.43);
      box(walnut, x, 0.433, z + 0.76, 0.62, 0.07, 0.52, 0.024);
      for (let a of [-1, 1]) {
        rod(steel, v(x + a * 0.27, 0.02, z + 0.51), v(x + a * 0.27, 0.43, z + 0.61), 0.024);
        rod(steel, v(x + a * 0.27, 0.02, z + 1.074), v(x + a * 0.27, 0.94, z + 1.03), 0.024);
      }
      box(oak, x, 0.84, z + 1.045, 0.677, 0.274, 0.057, 0.04).rotation.x = 0.08;
      for (let a of [-1, 1]) ball(steel, x + a * 0.27, 0.844, z + 1.077, 0.015, 0.015, 0.008);
      if ((row + col) % 3 === 0 || row === 1) {
        box('#285963', x - 0.12, 0.8, z, 0.646, 0.016, 0.446, 0.012);
        plane(paper, x - 0.12, 0.813, z, 0.624, 0.426).rotation.x = -pi / 2;
        rod('#e5a224', v(x + 0.247, 0.806, z - 0.117), v(x + 0.365, 0.806, z + 0.1), 0.011);
        rod('#30261f', v(x + 0.238, 0.806, z - 0.133), v(x + 0.247, 0.806, z - 0.117), 0.008);
      } else if ((row + col) % 2) stack(x + 0.36, 0.79, z - 0.08, 1);
    }
  // Batch static geometry by material.
  const groups = new Map();
  for (let m of pieces) {
    m.updateMatrix();
    let g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone();
    g.applyMatrix4(m.matrix);
    if (!groups.has(m.material)) groups.set(m.material, []);
    groups.get(m.material).push(g);
  }
  for (let [material, list] of groups) {
    const mesh = new T.Mesh(mergeGeometries(list), material);
    mesh.receiveShadow = true;
    mesh.castShadow =
      !material.isMeshBasicMaterial &&
      ![0xfff9ed, 0xfff5d9, 0xf0dcbc].includes(material.color.getHex());
    scene.add(mesh);
    list.forEach((g) => g.dispose());
  }
  pieces.length = 0;
  groups.clear();
  const light = new T.DirectionalLight('#fff1dd', 1.75);
  light.position.set(-4.6, 5.3, 5.6);
  light.target.position.set(0, 0, 1.8);
  scene.add(new T.HemisphereLight('#fff8ee', '#ffebda', 1.94), light, light.target);
  r.shadowMap.enabled = true;
  r.shadowMap.type = T.PCFShadowMap;
  light.castShadow = true;
  light.shadow.mapSize.set(2048, 2048);
  Object.assign(light.shadow.camera, {
    left: -6,
    right: 6,
    top: 6,
    bottom: -6,
    near: 0.2,
    far: 18,
  });
  light.shadow.normalBias = 0.015;
  light.shadow.bias = -0.00016;
  r.shadowMap.autoUpdate = false;
  r.shadowMap.needsUpdate = true;
  const target = v(),
    eye = v(),
    look = v(),
    base = v(),
    q = new T.Quaternion();
  let row = 1,
    col = 0,
    w = 1,
    h = 1,
    was = 0,
    dirty = true,
    init = true;
  function setSeat(i, j) {
    row = i;
    col = j;
    eye.set(col * 1.93, 1.21, 4.445 + row * 1.88);
    target.set(0.01, 1.32, 0.03);
    dirty = true;
  }
  function resize() {
    w = stage.clientWidth;
    h = stage.clientHeight;
    camera.aspect = w / h;
    r.setPixelRatio(Math.min(innerWidth < 750 ? 2 : 1.55, devicePixelRatio));
    r.setSize(w, h);
    css.setSize(w, h);
    dirty = true;
  }
  setSeat(1, 0);
  resize();
  const observer = new ResizeObserver(resize);
  observer.observe(stage);
  const home = person.position.clone();
  let talking = false,
    closeUp = 0;
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (document.hidden || !dirty) return;
    let dt = Math.min((now - was) / 1000, 0.3);
    was = now;
    if (init) {
      camera.position.copy(eye);
      look.copy(target);
      init = false;
    }
    let speed = matchMedia('(prefers-reduced-motion: reduce)').matches
      ? 1
      : 1 - Math.exp(-6.6 * dt);
    camera.position.lerp(eye, speed);
    look.lerp(target, speed);
    camera.lookAt(look);
    const dist = camera.position.distanceTo(look);
    let height = Math.max(
      4.15,
      Math.min(5.94, dist * 0.91),
      (camera.aspect < 1.12 ? 7.45 : Math.max(7.35, dist * 1.45)) / camera.aspect,
    );
    camera.fov = (2 * Math.atan(height / (2 * Math.max(4, dist))) * 180) / pi;
    camera.updateProjectionMatrix();
    closeUp += (Number(talking) - closeUp) * speed;
    if (Math.abs(closeUp - Number(talking)) < 0.001) closeUp = Number(talking);
    // Camera-local framing keeps the same portrait from every seat.
    const small = stage.clientWidth <= 640;
    const h = 2 * Math.tan((camera.fov * pi) / 360) * 2;
    const center = new T.Vector3(
      small ? 0 : -Math.min(225 / stage.clientWidth, 0.36) * h * camera.aspect,
      (small ? 0.09 : -0.54) * h,
      -2,
    )
      .applyQuaternion(camera.quaternion)
      .add(camera.position);
    person.position.copy(home).lerp(center, closeUp);
    person.quaternion.identity().slerp(camera.quaternion, closeUp);
    person.scale.setScalar(T.MathUtils.lerp(0.00355, (h * (small ? 0.76 : 2.08)) / 646, closeUp));
    panel.visible = closeUp < 0.55;
    if (dirty) {
      css.render(overlay, camera);
      dirty =
        closeUp !== Number(talking) ||
        eye.distanceTo(camera.position) > 0.0001 ||
        look.distanceTo(target) > 0.0001;
    }
    r.render(scene, camera);
  }
  let raf = requestAnimationFrame(frame);
  return {
    setSeat,
    discussion(on) {
      talking = on;
      dirty = true;
    },
    desk(on) {
      if (on) {
        eye.set(col * 1.93 - 0.12, 1.46, 3.88 + row * 1.88);
        target.set(col * 1.93 - 0.12, 0.805, 3.52 + row * 1.88);
      } else setSeat(row, col);
      dirty = true;
    },
    dispose() {
      cancelAnimationFrame(raf);
      observer.disconnect();
      scene.traverse((o) => {
        o.geometry?.dispose();
        o.material?.map?.dispose();
        o.material?.dispose();
      });
      light.shadow.dispose();
      r.dispose();
    },
  };
}
