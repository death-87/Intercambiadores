export function projectedBounds(points, angle = 0) {
 const cosine = Math.cos(angle), sine = Math.sin(angle);
 let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
 for (const {x, y} of points) {
  const horizontal = x * cosine + y * sine;
  const vertical = -x * sine + y * cosine;
  minX = Math.min(minX, horizontal);
  maxX = Math.max(maxX, horizontal);
  minY = Math.min(minY, vertical);
  maxY = Math.max(maxY, vertical);
 }
 return {minX, maxX, minY, maxY};
}

export function horizontalExportAngle(points, aspect) {
 if (!points.length) return 0;
 const measure = bounds => Math.max((bounds.maxX - bounds.minX) / aspect, bounds.maxY - bounds.minY);
 let angle = 0;
 const bounds = projectedBounds(points);
 if (bounds.maxX - bounds.minX >= aspect * (bounds.maxY - bounds.minY)) return 0;
 const original = measure(bounds);
 let best = original;
 for (let degrees = 5; degrees <= 90; degrees += 5) {
  for (const sign of degrees === 90 ? [1] : [-1, 1]) {
   const candidate = sign * degrees * Math.PI / 180;
   const size = measure(projectedBounds(points, candidate));
   if (size < best - original * .001) {
    best = size;
    angle = candidate;
   }
  }
 }
 return best < original * .98 ? angle : 0;
}
