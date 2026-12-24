// Derives the ExpandableListView packed-position formulas from real values.
var Java = (typeof bridge !== 'undefined') ? (bridge.default || bridge.Java || bridge) : undefined;
function hex(v) {
    var s = '';
    var n = v;
    for (var i = 0; i < 16; i++) {
        var digit = n % 16;
        if (digit < 0) digit += 16;
        s = digit.toString(16) + s;
        n = Math.floor(n / 16);
        if (n === 0) break;
    }
    return '0x' + s;
}
setTimeout(function () {
    Java.perform(function () {
        var E = Java.use('android.widget.ExpandableListView');
        function show(label, fn) {
            try { send({ type: 'info', text: label + ' = ' + fn() }); } catch (e) { send({ type: 'info', text: label + ' ERR ' + String(e).slice(0, 140) }); }
        }
        var g = [0, 1, 5, 2147483647];
        for (var i = 0; i < g.length; i++) {
            (function (gv) {
                show('ForGroup(' + gv + ')', function () { var p = E.getPackedPositionForGroup(gv); return hex(p) + ' long=' + p; });
                show('  ForGroup(' + gv + ') Group', function () { return E.getPackedPositionGroup(E.getPackedPositionForGroup(gv)); });
                show('  ForGroup(' + gv + ') Child', function () { return E.getPackedPositionChild(E.getPackedPositionForGroup(gv)); });
                show('  ForGroup(' + gv + ') Type', function () { return E.getPackedPositionType(E.getPackedPositionForGroup(gv)); });
            })(g[i]);
        }
        var c = [[0, 0], [0, 1], [1, 2], [5, 7], [2147483647, 134217727]];
        for (var j = 0; j < c.length; j++) {
            (function (cv) {
                show('ForChild(' + cv + ')', function () { var q = E.getPackedPositionForChild(cv[0], cv[1]); return hex(q) + ' long=' + q; });
                show('  ForChild(' + cv + ') Group', function () { return E.getPackedPositionGroup(E.getPackedPositionForChild(cv[0], cv[1])); });
                show('  ForChild(' + cv + ') Child', function () { return E.getPackedPositionChild(E.getPackedPositionForChild(cv[0], cv[1])); });
                show('  ForChild(' + cv + ') Type', function () { return E.getPackedPositionType(E.getPackedPositionForChild(cv[0], cv[1])); });
            })(c[j]);
        }
        show('Group(1)', function () { return E.getPackedPositionGroup(1); });
        show('Type(1)', function () { return E.getPackedPositionType(1); });
        show('Child(1)', function () { return E.getPackedPositionChild(1); });
        send({ type: 'done' });
    });
}, 500);
