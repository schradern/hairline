/* hairline interactive figures: a card with the values pointed at, and series highlighting, over the static SVG. Drawn
   from the targets in the figure's JSON (positions in pt from the top-left corner); hairline-reading.js decides what a
   place says. Shared by the Python and R packages. */
(function () {
  "use strict";
  var figure = document.currentScript.parentNode;
  var given = JSON.parse(figure.querySelector("script.hairline-targets").textContent);

  // One layout of the figure: `root` holds its SVG, overlay and card, `data` its targets. Returns what puts it back to
  // rest: the held card, or none.
  function interactive(root, data) {
    var overlay = root.querySelector("svg.hairline-overlay");
    var tip = root.querySelector(".hairline-tip");
    // The figure's label describes it and the series below read their values: the drawing's own texts (every tick
    // label) are left out of the accessibility tree.
    var drawing = root.querySelector("svg:not(.hairline-overlay)");
    if (drawing) { drawing.setAttribute("aria-hidden", "true"); }
    var NS = "http://www.w3.org/2000/svg";

    function element(name, attributes, parent) {
      var node = document.createElementNS(NS, name);
      Object.keys(attributes).forEach(function (key) { node.setAttribute(key, attributes[key]); });
      parent.appendChild(node);
      return node;
    }

    function points(list) { return list.map(function (point) { return point[0] + "," + point[1]; }).join(" "); }

    // A mark is drawn in its series colour unless it gives its own; "edge" outlines it, "hit" only takes the pointer.
    function draw(series, parent, hit) {
      var reach = data.style.hit;
      series.marks.forEach(function (mark) {
        if (mark.hit && !hit) { return; }
        var paint = hit ? "transparent" : (mark.color || series.color);
        var node;
        if (mark.line) {
          node = element("polyline", { points: points(mark.line), fill: "none", stroke: paint,
            "stroke-width": hit ? Math.max(reach, mark.width) : mark.width, "stroke-linejoin": "round" }, parent);
        } else if (mark.dot) {
          node = element("circle", { cx: mark.dot[0], cy: mark.dot[1], r: hit ? Math.max(reach / 2, mark.r) : mark.r,
            fill: paint }, parent);
        } else if (mark.diamond) {
          var x = mark.diamond[0], y = mark.diamond[1], r = hit ? Math.max(reach / 2, mark.r) : mark.r;
          node = element("polygon", { points: points([[x - r, y], [x, y - r], [x + r, y], [x, y + r]]), fill: paint },
            parent);
        } else if (mark.rect) {
          node = element("rect", { x: mark.rect[0], y: mark.rect[1], width: mark.rect[2],
            height: Math.max(mark.rect[3], hit ? reach : 0), fill: paint,
            "fill-opacity": hit || mark.alpha === undefined ? 1 : mark.alpha }, parent);
          if (hit && mark.rect[3] < reach) { node.setAttribute("y", mark.rect[1] + mark.rect[3] / 2 - reach / 2); }
        } else if (mark.polygon) {
          node = element("polygon", { points: points(mark.polygon), fill: paint,
            "fill-opacity": hit ? 1 : (mark.alpha === undefined ? 1 : mark.alpha) }, parent);
        }
        if (node && mark.edge && !hit) {
          node.setAttribute("stroke", mark.edge);
          node.setAttribute("stroke-width", mark.edge_width || 1);
        }
      });
    }

    var reader = hairlineReading(data);
    var veil = element("g", { "class": "hairline-veil" }, overlay);
    data.panels.forEach(function (box) {
      element("rect", { x: box[0], y: box[1], width: box[2], height: box[3], fill: data.style.surface,
        "fill-opacity": data.style.veil }, veil);
    });
    var focus = element("g", { "class": "hairline-veil" }, overlay);
    var guide = element("g", { "class": "hairline-guide" }, overlay);
    var hits = element("g", {}, overlay);

    // Screen readers hear one sentence as the reading changes; the card shows the same values to the eye.
    tip.setAttribute("aria-hidden", "true");
    var spoken = html("div", "hairline-spoken", root);
    spoken.setAttribute("role", "status");
    spoken.setAttribute("aria-live", "polite");

    function html(name, className, parent, content) {
      var node = document.createElement(name);
      node.className = className;
      if (content !== undefined) { node.textContent = content; }
      parent.appendChild(node);
      return node;
    }

    function empty(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }

    function swatch(color, parent) { html("i", "hairline-swatch", parent).style.background = color; }

    function fill(card) {
      empty(tip);
      if (card.head) {
        var head = html("div", "hairline-tip-head", tip);
        if (card.color) { swatch(card.color, head); }
        head.appendChild(document.createTextNode(card.head));
      }
      if (card.rows.length) {
        var list = html("div", "hairline-tip-rows", tip);
        card.rows.forEach(function (row) {
          var name = html("span", "hairline-tip-name" + (row.quiet ? " hairline-quiet" : ""), list);
          if (row.color) { swatch(row.color, name); }
          name.appendChild(document.createTextNode(row.name));
          html("span", "hairline-tip-value" + (row.quiet ? " hairline-quiet" : ""), list, row.value);
        });
      }
      if (card.body) { html("div", "hairline-tip-body", tip, card.body); }
    }

    // The card is set in the figure's label size, but never below what a phone can show nor above a page's own text.
    var SMALLEST = 12, LARGEST = 15, GAP = 12, FADE = 32;

    // The part of the figure in view, in its own px: all of it, unless it scrolls sideways.
    function inView() {
      var view = root.parentNode;
      var faded = view.matches(".hairline-scrolls:not(.hairline-end)") ? FADE : 0;
      return { left: view.scrollLeft, right: Math.min(root.clientWidth, view.scrollLeft + view.clientWidth - faded) };
    }

    // Beside a moment's rule, on the side with room, or centred above a mark (below it at the figure's top edge);
    // always inside the part of the figure in view.
    function place(card) {
      var scale = root.clientWidth / data.width, seen = inView();
      fill(card);
      tip.style.fontSize = Math.max(SMALLEST, Math.min(LARGEST, data.style.size * scale)) + "px";
      var width = tip.offsetWidth, height = tip.offsetHeight, x = card.at[0] * scale, y = card.at[1] * scale;
      var left = x - width / 2, top = y - height - GAP;
      if (card.beside) {
        var right = x + GAP + width <= seen.right || x < (seen.left + seen.right) / 2;
        left = right ? x + GAP : x - GAP - width;
        top = y - height / 2;
      } else if (top < 0) { top = y + GAP; }
      tip.style.left = Math.max(seen.left, Math.min(seen.right - width, left)) + "px";
      tip.style.top = Math.max(0, Math.min(data.height * scale - height, top)) + "px";
      tip.classList.add("hairline-on");
      if (spoken.textContent !== card.text) { spoken.textContent = card.text; }
    }

    function clearCard() {
      tip.classList.remove("hairline-on");
      guide.classList.remove("hairline-on");
      spoken.textContent = "";
    }

    // The rule at the moment read, through every panel that answers, and a point on each line at its value.
    function mark(card) {
      empty(guide);
      card.rules.forEach(function (rule) {
        var box = data.panels[rule.panel];
        element("line", { x1: rule.x, x2: rule.x, y1: box[1], y2: box[1] + box[3], stroke: data.style.ink,
          "stroke-width": 0.6, "stroke-opacity": 0.45 }, guide);
      });
      card.dots.forEach(function (dot) {
        element("circle", { cx: dot.at[0], cy: dot.at[1], r: dot.quiet ? 2 : 2.8, fill: dot.color,
          stroke: data.style.surface, "stroke-width": 1.2 }, guide);
      });
      guide.classList.toggle("hairline-on", card.rules.length + card.dots.length > 0);
    }

    // The series drawn in `focus`: moving along one series moves its card only, without drawing its marks again.
    var focused = null;

    // Shows `card` with its series lifted out of the others; without a series, all lines keep their weight.
    function render(series, card) {
      if (series && series !== focused) {
        empty(focus);
        draw(series, focus, false);
        focused = series;
      }
      // A series hovered only (a box under its own text) shows its card without fading the others.
      var drawn = Boolean(series) && series.marks.some(function (item) { return !item.hit; });
      veil.classList.toggle("hairline-on", drawn);
      focus.classList.toggle("hairline-on", Boolean(series));
      if (card) { mark(card); place(card); } else { clearCard(); }
    }

    function hide() { render(null, null); }

    // The figures on one page answer each other (a report's, or several in one document): pointing at a series
    // highlights the series of the same name and colour in every other figure. hairline keeps a group's colour across
    // charts, so the two together are the same group; a name alone could be a chart's own title.
    function linkKey(series) { return series.name + "\n" + String(series.color).toLowerCase().slice(0, 7); }
    var byKey = {}, linked = window.hairlineFigures = window.hairlineFigures || [];
    // A click holds what is read in view: its card can then be selected and copied. The next click on it, a click
    // beside the marks or Escape lets go.
    var pinned = null;
    function rest() { if (pinned) { render(pinned.series, pinned.card); } else { hide(); } }
    var self = {
      echo: function (key) { var series = byKey[key]; if (series) { render(series, null); } else { rest(); } },
      clear: rest
    };
    linked.push(self);

    function others(act) { linked.forEach(function (figure) { if (figure !== self) { act(figure); } }); }

    function show(series, card) {
      render(series, card);
      if (!series) { others(function (figure) { figure.clear(); }); return; }
      var key = linkKey(series);
      others(function (figure) { figure.echo(key); });
    }

    function leave() {
      if (pinned) { show(pinned.series, pinned.card); return; }
      hide();
      others(function (figure) { figure.clear(); });
    }

    function release() {
      pinned = null;
      tip.classList.remove("hairline-tip-pinned");
      leave();
    }

    function pin(series, card) {
      var key = card ? card.key : null;
      if (pinned && pinned.series === series && pinned.key === key) { release(); return; }
      pinned = { series: series, card: card, key: key };
      tip.classList.add("hairline-tip-pinned");
      show(series, card);
    }

    function nearest(series, at) {
      var best = series.tips[0], distance = Infinity;
      series.tips.forEach(function (candidate) {
        var dx = candidate.at[0] - at[0], dy = candidate.at[1] - at[1], gap = dx * dx + dy * dy;
        if (gap < distance) { distance = gap; best = candidate; }
      });
      return best;
    }

    // What `series` says at the pointer: a line at the pointer's moment, any other mark at its nearest value.
    function pointed(series, event) {
      var at = pointer(event);
      if (!at || !series.tips.length) { return null; }
      var panel = reader.isLine(series) ? reader.panel(at) : -1;
      return (panel >= 0 && reader.moment(panel, at, series)) || reader.tip(series, nearest(series, at));
    }

    // Anywhere in a panel with lines reads its nearest moment, so no line has to be hit exactly; a finger moves the
    // reading sideways while the page still scrolls up and down. Drawn first: the marks themselves lie above it.
    data.panels.forEach(function (box, panel) {
      if (!reader.hasLines(panel)) { return; }
      var area = element("rect", { x: box[0], y: box[1], width: box[2], height: box[3], fill: "transparent",
        "class": "hairline-hit hairline-scrub" }, hits);
      function moment(event) { var at = pointer(event); return at && reader.moment(panel, at); }
      function read(event) { var card = moment(event); if (card) { show(null, card); } }
      area.addEventListener("pointerdown", read);
      area.addEventListener("pointermove", read);
      area.addEventListener("pointerleave", function (event) { if (event.pointerType !== "touch") { leave(); } });
      area.addEventListener("click", function (event) { var card = moment(event); if (card) { pin(null, card); } });
    });

    var byName = {};
    data.series.forEach(function (series) {
      byName[series.name] = series;
      byKey[linkKey(series)] = series;
      var group = element("g", { "class": "hairline-hit" + (reader.isLine(series) ? " hairline-scrub" : ""),
        tabindex: 0, role: "img", "aria-label": series.name }, hits);
      draw(series, group, true);
      group.addEventListener("pointermove", function (event) { show(series, pointed(series, event)); });
      // A finger lifted leaves the card up to be read; the next touch elsewhere takes it away (below).
      group.addEventListener("pointerleave", function (event) { if (event.pointerType !== "touch") { leave(); } });
      group.addEventListener("click", function (event) { pin(series, pointed(series, event)); });
      // The keyboard reads a series value by value: the arrow keys step through its tips, Home and End jump to the
      // first and last, Enter or the space bar holds the value (as a click does), Escape lets go and hides the card.
      var step = 0;
      function current() { return series.tips[step] ? reader.tip(series, series.tips[step]) : null; }
      function read() { show(series, current()); }
      // A click focuses its series too; what it points at stays, instead of the first value.
      group.addEventListener("focus", function () { if (group.matches(":focus-visible")) { read(); } });
      group.addEventListener("blur", leave);
      group.addEventListener("keydown", function (event) {
        var last = series.tips.length - 1;
        var next = { ArrowRight: step + 1, ArrowDown: step + 1, ArrowLeft: step - 1, ArrowUp: step - 1, Home: 0,
          End: last }[event.key];
        if (event.key === "Escape") { release(); }
        else if (event.key === "Enter" || event.key === " ") { pin(series, current()); }
        else if (next === undefined || last < 0) { return; }
        else { step = Math.max(0, Math.min(last, next)); read(); }
        event.preventDefault();
      });
    });
    document.addEventListener("pointerdown", function (event) {
      var hit = event.target instanceof Element && event.target.closest(".hairline-hit");
      if ((hit && root.contains(hit)) || tip.contains(event.target)) { return; }
      if (!pinned && event.pointerType !== "touch") { return; }
      // This layout alone: another one, or another figure, may be what was just touched.
      pinned = null;
      tip.classList.remove("hairline-tip-pinned");
      hide();
    });
    data.legend.forEach(function (entry) {
      var series = byName[entry.name];
      if (!series) { return; }
      var box = element("rect", { x: entry.box[0], y: entry.box[1], width: entry.box[2], height: entry.box[3],
        fill: "transparent", "class": "hairline-hit", tabindex: 0, role: "img", "aria-label": entry.name }, hits);
      box.addEventListener("pointerenter", function () { show(series, null); });
      box.addEventListener("pointerleave", leave);
      box.addEventListener("focus", function () { show(series, null); });
      box.addEventListener("blur", leave);
      box.addEventListener("click", function () { pin(series, null); });
      box.addEventListener("keydown", function (event) {
        if (event.key === "Escape") { release(); }
        else if (event.key === "Enter" || event.key === " ") { pin(series, null); }
        else { return; }
        event.preventDefault();
      });
    });

    // The values the tips show, as a CSV file: a row per tip, its series first, then its values under the axis titles
    // where every series gives them, else as the tip writes them. Numbers are unrounded, with the locale's decimal mark
    // and nothing else a program could trip over. A text a spreadsheet would run as a formula gets a leading
    // apostrophe; the byte order mark lets spreadsheets read the file as UTF-8.
    function csvCell(value) {
      var cell = String(value);
      if (/^[=+\-@\t\r]/.test(cell)) { cell = "'" + cell; }
      return /[",;\n\r]/.test(cell) || cell !== cell.trim() ? "\"" + cell.replace(/"/g, "\"\"") + "\"" : cell;
    }

    // A tip's text after its series name; empty where the tip only repeats the name (a box under its own text).
    function tipValue(series, found) {
      var prefix = series.name + ": ";
      if (found.text === series.name) { return ""; }
      return series.name && found.text.indexOf(prefix) === 0 ? found.text.slice(prefix.length) : found.text;
    }

    function csvValue(found, index) {
      var number = found.raw && found.raw[index];
      return number ? number.replace(".", data.csv.decimal) : csvCell(found.values[index]);
    }

    function csvText() {
      var options = data.csv, columns = null, uniform = true;
      data.series.forEach(function (series) {
        if (!series.tips.length) { return; }
        var given = series.columns && series.tips.every(function (found) { return found.values; });
        if (!given || (columns && columns.join("\n") !== series.columns.join("\n"))) { uniform = false; }
        columns = columns || (given ? series.columns : null);
      });
      uniform = uniform && columns !== null;
      var rows = [[options.series].concat(uniform ? columns : [options.value]).map(csvCell)];
      data.series.forEach(function (series) {
        series.tips.forEach(function (found) {
          rows.push([csvCell(series.name)].concat(uniform
            ? found.values.map(function (value, index) { return csvValue(found, index); })
            : [csvCell(tipValue(series, found))]));
        });
      });
      return "\ufeff" + rows.map(function (row) { return row.join(options.separator); }).join("\r\n") + "\r\n";
    }

    function download() {
      var link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([csvText()], { type: "text/csv;charset=utf-8" }));
      link.download = data.csv.file;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(function () { URL.revokeObjectURL(link.href); }, 0);
    }

    // Surfaces turn: dragging or the arrow keys draw the scene again from another angle (hairline-scene.js), Home or a
    // double click returns to the printed view, and a pointer on the surface reads its nearest grid point.
    function text(item, size, parent) {
      var node = element("text", { x: item.x, y: item.y, fill: item.color, "font-size": size,
        "font-family": data.style.font, "text-anchor": { left: "start", center: "middle", right: "end" }[item.align] },
        parent);
      node.textContent = item.text;
    }

    function inside(point, polygon) {
      var found = false;
      for (var i = 0, j = polygon.length - 1; i < polygon.length; j = i, i += 1) {
        var a = polygon[i], b = polygon[j];
        if ((a[1] > point[1]) !== (b[1] > point[1]) &&
            point[0] < (b[0] - a[0]) * (point[1] - a[1]) / (b[1] - a[1]) + a[0]) { found = !found; }
      }
      return found;
    }

    function pointer(event) {
      var matrix = overlay.getScreenCTM();
      if (!matrix) { return null; }
      var cursor = overlay.createSVGPoint();
      cursor.x = event.clientX;
      cursor.y = event.clientY;
      var at = cursor.matrixTransform(matrix.inverse());
      return [at.x, at.y];
    }

    function drawScene(shown, scene, parent) {
      while (parent.firstChild) { parent.removeChild(parent.firstChild); }
      shown.lines.forEach(function (line) {
        element("polyline", { points: points(line.points), fill: "none", stroke: line.color,
          "stroke-width": line.width }, parent);
      });
      shown.cells.forEach(function (cell) {
        element("polygon", { points: points(cell.points), fill: cell.fill, stroke: cell.fill,
          "stroke-width": scene.seam, "stroke-linejoin": "miter" }, parent);
      });
      shown.texts.forEach(function (item) { text(item, scene.text.size, parent); });
    }

    // The grid point nearest `at` on the frontmost cell under it, as [cell, corner index], or null off the surface.
    function nearestPoint(shown, at) {
      for (var k = shown.cells.length - 1; k >= 0; k -= 1) {
        var cell = shown.cells[k];
        if (!inside(at, cell.points)) { continue; }
        var distances = cell.points.map(function (p) { return Math.pow(p[0] - at[0], 2) + Math.pow(p[1] - at[1], 2); });
        return [cell, distances.indexOf(Math.min.apply(null, distances))];
      }
      return null;
    }

    function tipText(scene, corner) {
      return scene.titles.x.text + " " + scene.tips.x[corner[0]] + ", " + scene.titles.y.text + " " +
        scene.tips.y[corner[1]] + ": " + scene.tips.z[corner[1]][corner[0]];
    }

    // The outlines that mark one grid point: the surface cell under the pointer, the heatmap cell of the same point
    // and a ring at the point on the surface.
    function pointMarks(scene, layer) {
      var stroke = { fill: "none", stroke: data.style.ink, "stroke-width": 1, display: "none" };
      var surface = element("polygon", stroke, layer), cell = element("rect", stroke, layer);
      var ring = element("circle", Object.assign({ r: 2.5 }, stroke), layer), cells = {};
      (scene.flat ? scene.flat.cells : []).forEach(function (found) { cells[found[4] + "," + found[5]] = found; });
      function show(node, attributes) {
        Object.keys(attributes).forEach(function (key) { node.setAttribute(key, attributes[key]); });
        node.setAttribute("display", "inline");
      }
      return {
        cells: scene.flat ? scene.flat.cells : [],
        clear: function () {
          [surface, cell, ring].forEach(function (node) { node.setAttribute("display", "none"); });
          clearCard();
        },
        surface: function (polygon) { show(surface, { points: points(polygon) }); },
        cell: function (corner) {
          var found = cells[corner[0] + "," + corner[1]];
          if (found) { show(cell, { x: found[0], y: found[1], width: found[2], height: found[3] }); }
        },
        ring: function (at) { if (at) { show(ring, { cx: at[0], cy: at[1] }); } }
      };
    }

    function say(at, content) { place(Object.assign({ at: at, text: content }, reader.plain(content))); }

    function readPoint(scene, shown, at, marks) {
      var found = nearestPoint(shown, at);
      var corner = found && found[0].corners[found[1]];
      marks.clear();
      if (!corner || !scene.tips.z[corner[1]][corner[0]]) { return; }
      marks.surface(found[0].points);
      marks.cell(corner);
      say(found[0].points[found[1]], tipText(scene, corner));
    }

    // A pointer on the heatmap beside a surface: its cell, and the same grid point marked on the surface.
    function readCell(scene, shown, at, marks) {
      marks.clear();
      var found = marks.cells.filter(function (cell) {
        return at[0] >= cell[0] && at[0] <= cell[0] + cell[2] && at[1] >= cell[1] && at[1] <= cell[1] + cell[3];
      })[0];
      if (!found || !scene.tips.z[found[5]][found[4]]) { return; }
      var corner = [found[4], found[5]];
      marks.cell(corner);
      marks.ring(shown.vertex(corner[0], corner[1]));
      say([found[0] + found[2] / 2, found[1]], tipText(scene, corner));
    }

    function bindCells(scene, layer, surface) {
      var box = scene.flat.box;
      var hit = element("rect", { x: box[0], y: box[1], width: box[2], height: box[3], fill: "transparent",
        "class": "hairline-hit" }, layer);
      hit.addEventListener("pointermove", function (event) { var at = pointer(event); if (at) { surface.cell(at); } });
      hit.addEventListener("pointerleave", surface.leave);
    }

    // Pointer and keys of a turnable surface: dragging and the arrow keys call turn(azimuth, elevation) from the
    // current view, Home, Escape and a double click turn back to the printed one.
    function bindTurning(hit, surface) {
      var drag = null, turning = surface.scene.turning, printed = surface.scene.view;
      hit.addEventListener("pointerdown", function (event) {
        hit.setPointerCapture(event.pointerId);
        drag = { x: event.clientX, y: event.clientY, view: surface.view() };
      });
      hit.addEventListener("pointermove", function (event) {
        if (!drag) { var at = pointer(event); if (at) { surface.read(at); } return; }
        var rate = turning.drag_degrees_per_pt * data.width / root.clientWidth;
        surface.turn(drag.view.azimuth - (event.clientX - drag.x) * rate,
          drag.view.elevation + (event.clientY - drag.y) * rate);
      });
      hit.addEventListener("pointerup", function () { drag = null; });
      hit.addEventListener("pointercancel", function () { drag = null; });
      hit.addEventListener("pointerleave", function () { if (!drag) { surface.leave(); } });
      hit.addEventListener("dblclick", function () { surface.turn(printed.azimuth, printed.elevation); });
      hit.addEventListener("keydown", function (event) {
        var view = surface.view();
        var steps = { ArrowLeft: [turning.turn_step, 0], ArrowRight: [-turning.turn_step, 0],
          ArrowUp: [0, turning.tilt_step], ArrowDown: [0, -turning.tilt_step] }[event.key];
        if (steps) { surface.turn(view.azimuth + steps[0], view.elevation + steps[1]); }
        else if (event.key === "Home" || event.key === "Escape") { surface.turn(printed.azimuth, printed.elevation); }
        else { return; }
        event.preventDefault();
      });
    }

    function turnable(scene) {
      var box = scene.box || data.panels[scene.panel], printed = scene.view;
      var first = hairlineSceneShapes(scene, box, printed, Infinity);
      if (!first) { return; }
      var layer = element("g", {}, overlay);
      var cover = element("rect", { x: box[0], y: box[1], width: box[2], height: box[3], fill: data.style.surface,
        display: "none" }, layer);
      var drawn = element("g", {}, layer);
      var marks = pointMarks(scene, layer);
      var hit = element("rect", { x: box[0], y: box[1], width: box[2], height: box[3], fill: "transparent",
        tabindex: 0, role: "img", "aria-label": scene.hint, "class": "hairline-hit hairline-turn" }, layer);
      var view = { elevation: printed.elevation, azimuth: printed.azimuth }, shown = first, frame = 0;

      function draw() {
        frame = 0;
        var turned = view.elevation !== printed.elevation || view.azimuth !== printed.azimuth;
        shown = turned ? hairlineSceneShapes(scene, box, view, first.scale) || shown : first;
        cover.setAttribute("display", turned ? "inline" : "none");
        drawScene(turned ? shown : { lines: [], cells: [], texts: [] }, scene, drawn);
      }
      var surface = {
        scene: scene,
        view: function () { return view; },
        read: function (at) { readPoint(scene, shown, at, marks); },
        cell: function (at) { readCell(scene, shown, at, marks); },
        leave: function () { marks.clear(); hide(); },
        turn: function (azimuth, elevation) {
          var limits = scene.turning.elevation_limits;
          view = { azimuth: ((azimuth + 180) % 360 + 360) % 360 - 180,
            elevation: Math.min(limits[1], Math.max(limits[0], elevation)) };
          marks.clear();
          if (!frame) { frame = window.requestAnimationFrame(draw); }
        }
      };
      bindTurning(hit, surface);
      if (scene.flat) { bindCells(scene, layer, surface); }
      hit.addEventListener("focus", function () { say([box[0] + box[2] / 2, box[1]], scene.hint); });
      hit.addEventListener("blur", hide);
    }

    if (data.csv && data.series.some(function (series) { return series.tips.length; })) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "hairline-download";
      button.textContent = data.csv.download;
      // In line with the panels' right edge, where the figure's own texts end.
      var edge = Math.max.apply(null, data.panels.map(function (box) { return box[0] + box[2]; }).concat(0));
      button.style.marginRight = Math.max(0, 100 * (1 - edge / data.width)) + "%";
      button.addEventListener("click", download);
      figure.appendChild(button);
      figure.hairlineCsv = csvText;
    }

    if (data.scenes && typeof hairlineSceneShapes === "function") { data.scenes.forEach(turnable); }
    return rest;
  }

  var views = Array.prototype.slice.call(figure.querySelectorAll(".hairline-view"));
  function stageOf(view) { return view.firstElementChild; }

  // A narrow figure shows its phone layout, which always fits. A chart without one keeps its text at the least size
  // and scrolls sideways, unless it is only a little too wide.
  var WORTH_SCROLLING = 1.3, drawnWidth = 0;
  function fit() {
    var width = figure.clientWidth, narrow = width > 0 && width < given.narrow.below;
    var phone = narrow && views.length > 1;
    figure.classList.toggle("hairline-narrow", phone);
    var view = views[phone ? 1 : 0], least = given.width * given.narrow.text / given.style.size;
    var scrolls = narrow && !phone && least > width * WORTH_SCROLLING;
    stageOf(view).style.width = scrolls ? least + "px" : "";
    view.classList.toggle("hairline-scrolls", scrolls);
    edge(view);
    // A new width moves everything: a held card finds its place again, any other goes.
    if (width !== drawnWidth) { drawnWidth = width; settle.forEach(function (act) { act(); }); }
  }

  // The faded right edge says there is more; it goes at the end.
  function edge(view) {
    view.classList.toggle("hairline-end", view.scrollLeft + view.clientWidth >= view.scrollWidth - 2);
  }

  var settle = views.map(function (view, index) {
    var rest = interactive(stageOf(view), index ? given.phone : given);
    view.addEventListener("scroll", function () { edge(view); }, { passive: true });
    return rest;
  });
  fit();
  if (window.ResizeObserver) { new ResizeObserver(fit).observe(figure); }
  else { window.addEventListener("resize", fit); }
}());
