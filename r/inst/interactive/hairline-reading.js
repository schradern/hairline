/* hairline readings: what a figure says at one place, without touching the page. A line panel is read at a moment,
   for every line in it; bars are read by category, for every group; every other mark says its own values. Shared by
   the Python and R packages. Exposes hairlineReading(data), whose calls return
   { series, key, text, at, beside, head, rows, body, dots, rules }. */
var hairlineReading = (function () {
  "use strict";
  // Positions are rounded to 0.01 pt; two closer than this are the same place.
  var SAME = 0.021, MOST_ROWS = 8, SHORT_VALUE = 28;
  var PAIR = /^(\S.*?)\s+([\u2212\u2013\u00b1<>\u2264\u2265-]?\d.*|\u2013)$/;

  function every(list, test) { return list.length > 0 && list.every(test); }

  function panelAt(panels, at) {
    for (var i = 0; i < panels.length; i += 1) {
      var box = panels[i];
      if (at[0] >= box[0] - 1 && at[0] <= box[0] + box[2] + 1 && at[1] >= box[1] - 1 && at[1] <= box[1] + box[3] + 1) {
        return i;
      }
    }
    return -1;
  }

  // A steps line runs only across and down: between two of its points it keeps the earlier value.
  function isStepped(series) {
    return every(series.marks, function (mark) {
      return mark.line.length > 2 && mark.line.every(function (point, i) {
        var before = mark.line[i - 1];
        return !before || Math.abs(point[0] - before[0]) < SAME || Math.abs(point[1] - before[1]) < SAME;
      });
    });
  }

  function kindOf(series) {
    if (!series.columns || !every(series.tips, function (tip) { return tip.values; })) { return "text"; }
    if (every(series.marks, function (mark) { return mark.line; })) { return "line"; }
    if (every(series.marks, function (mark) { return mark.rect; })) { return "bar"; }
    return every(series.marks, function (mark) { return mark.dot; }) ? "point" : "text";
  }

  // The last of `tips` (sorted by x) at or before `x`, as its index; -1 before the first.
  function lastBefore(tips, x) {
    var low = 0, high = tips.length;
    while (low < high) {
      var middle = (low + high) >> 1;
      if (tips[middle].at[0] <= x + SAME) { low = middle + 1; } else { high = middle; }
    }
    return low - 1;
  }

  function nearestTip(tips, x) {
    var index = lastBefore(tips, x), before = tips[index], after = tips[index + 1];
    if (!before || !after) { return before || after; }
    return x - before.at[0] <= after.at[0] - x ? before : after;
  }

  // What one line says at `x`: a steps line its running value, any other line only a value it has there.
  function valueAt(line, x) {
    var index = lastBefore(line.tips, x), tip = line.tips[index];
    if (!tip || (index === line.tips.length - 1 && x > tip.at[0] + SAME)) { return null; }
    return line.stepped || x - tip.at[0] <= SAME ? tip : null;
  }

  // "Median 4.2, n 64" as rows; null where the text does not list named values.
  function pairs(text) {
    var found = text.split(", ").map(function (part) { return PAIR.exec(part); });
    return found.length > 1 && found.every(Boolean) ?
      found.map(function (pair) { return { name: pair[1], value: pair[2] }; }) : null;
  }

  // A tip that is only text: its name and value where it has them, a list where it names several, else as written.
  function textCard(series, text) {
    var prefix = series ? series.name + ": " : "", color = series ? series.color : null;
    if (text.indexOf("\n") >= 0) { return { rows: [], body: text }; }
    var cut = prefix && text.indexOf(prefix) === 0 ? prefix.length - 2 : text.lastIndexOf(": ");
    if (cut < 1) { return { rows: [], body: text }; }
    var name = text.slice(0, cut), value = text.slice(cut + 2), list = pairs(value);
    if (list) { return { head: name, color: color, rows: list }; }
    if (value.length > SHORT_VALUE) { return { head: name, color: color, rows: [], body: value }; }
    return { rows: [{ name: name, value: value, color: color }] };
  }

  function headed(column, value) { return column === "x" ? value : column + " " + value; }

  function row(series, tip, active) {
    return { name: series.name, value: tip.values[1], color: series.color, at: tip.at, quiet: Boolean(active) &&
      active !== series };
  }

  function indexed(data) {
    var lines = data.panels.map(function () { return []; }), bars = {}, kinds = new Map();
    data.series.forEach(function (series) {
      var kind = kindOf(series), split = {};
      kinds.set(series, kind);
      if (kind !== "line" && kind !== "bar") { return; }
      series.tips.forEach(function (tip) {
        var panel = panelAt(data.panels, tip.at);
        if (panel < 0) { return; }
        if (kind === "line") { (split[panel] = split[panel] || []).push(tip); return; }
        var key = panel + "\n" + tip.values[0];
        (bars[key] = bars[key] || []).push({ series: series, tip: tip });
      });
      Object.keys(split).forEach(function (panel) {
        var tips = split[panel].sort(function (a, b) { return a.at[0] - b.at[0]; });
        lines[panel].push({ series: series, tips: tips, stepped: isStepped(series), panel: Number(panel) });
      });
    });
    return { lines: lines, bars: bars, kinds: kinds };
  }

  // Lines in panels with the same x axis are read together: small multiples answer for one moment at once. The axis is
  // the same where a panel is as wide and has the same moment at the same distance from its left edge.
  function alignedLines(data, index, panel, x, moment) {
    var own = data.panels[panel], names = {}, found = [];
    index.lines[panel].forEach(function (line) { names[line.series.name] = true; });
    index.lines.forEach(function (lines, other) {
      var box = data.panels[other];
      if (other === panel || Math.abs(box[2] - own[2]) > 1) { return; }
      lines.forEach(function (line) {
        var tip = valueAt(line, x - own[0] + box[0]);
        if (tip && tip.values[0] === moment && !names[line.series.name]) {
          names[line.series.name] = true;
          found.push({ line: line, tip: tip });
        }
      });
    });
    return found;
  }

  function byHeight(a, b) { return a.line.panel - b.line.panel || a.tip.at[1] - b.tip.at[1]; }

  // The lines of a crowded panel nearest the pointer, so the card never outgrows the figure.
  function nearestLines(found, y) {
    return found.slice().sort(function (a, b) {
      return Math.abs(a.tip.at[1] - y) - Math.abs(b.tip.at[1] - y);
    }).slice(0, MOST_ROWS);
  }

  function readLines(data, index, panel, at, active, chosen) {
    var lines = index.lines[panel], asked = lines.filter(function (line) { return !active || line.series === active; });
    if (!asked.length) { return null; }
    var tip = chosen || asked.map(function (line) { return nearestTip(line.tips, at[0]); })
      .reduce(function (best, next) {
        return Math.abs(next.at[0] - at[0]) < Math.abs(best.at[0] - at[0]) ? next : best;
      });
    var x = tip.at[0], found = [];
    lines.forEach(function (line) {
      var value = line.series === active ? tip : valueAt(line, x);
      if (value) { found.push({ line: line, tip: value }); }
    });
    var others = alignedLines(data, index, panel, x, tip.values[0]);
    if (found.length + others.length <= MOST_ROWS) { found = found.concat(others); }
    if (found.length > MOST_ROWS) { found = nearestLines(found, active ? tip.at[1] : at[1]); }
    found.sort(byHeight);
    var columns = asked[0].series.columns, rules = {};
    function across(item) { return x - data.panels[panel][0] + data.panels[item.line.panel][0]; }
    found.forEach(function (item) { rules[item.line.panel] = { panel: item.line.panel, x: across(item) }; });
    return { series: active || null, key: panel + "\n" + x + "\n" + (active ? active.name : ""),
      text: active ? tip.text : found.map(function (item) { return item.tip.text; }).join("; "),
      at: [x, active ? tip.at[1] : at[1]], beside: true, head: headed(columns[0], tip.values[0]),
      rules: Object.keys(rules).map(function (key) { return rules[key]; }),
      rows: found.map(function (item) { return row(item.line.series, item.tip, active); }),
      dots: found.map(function (item) {
        return { at: [across(item), item.tip.at[1]], color: item.line.series.color, quiet: Boolean(active) &&
          item.line.series !== active };
      }) };
  }

  function readTip(data, index, series, tip) {
    var kind = index.kinds.get(series), panel = panelAt(data.panels, tip.at);
    var found = { series: series, key: series.name + "\n" + tip.at + "\n" + tip.text, text: tip.text, at: tip.at,
      beside: false, rows: [], dots: [], rules: [] };
    if (kind === "line" && panel >= 0) { return readLines(data, index, panel, tip.at, series, tip); }
    if (kind === "bar" && panel >= 0) {
      var group = index.bars[panel + "\n" + tip.values[0]];
      if (group.length > MOST_ROWS) { group = group.filter(function (item) { return item.series === series; }); }
      found.head = tip.values[0];
      found.rows = group.map(function (item) { return row(item.series, item.tip, series); });
      return found;
    }
    if (kind === "point") {
      found.head = series.name;
      found.color = series.color;
      found.rows = tip.values.map(function (value, i) { return { name: series.columns[i], value: value }; });
      found.dots = [{ at: tip.at, color: series.color }];
      return found;
    }
    return Object.assign(found, textCard(series, tip.text));
  }

  return function (data) {
    var index = indexed(data);
    return {
      hasLines: function (panel) { return index.lines[panel].length > 0; },
      isLine: function (series) { return index.kinds.get(series) === "line"; },
      moment: function (panel, at, series) { return readLines(data, index, panel, at, series || null, null); },
      panel: function (at) { return panelAt(data.panels, at); },
      tip: function (series, tip) { return readTip(data, index, series, tip); },
      plain: function (text) { return textCard(null, text); }
    };
  };
}());
if (typeof module !== "undefined") { module.exports = hairlineReading; }
