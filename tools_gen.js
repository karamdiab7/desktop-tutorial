if(!Array.isArray)Array.isArray=function(o){return Object.prototype.toString.call(o)==="[object Array]"};if(!Array.prototype.map)Array.prototype.map=function(f){var o=[],i;for(i=0;i<this.length;i++)o.push(f(this[i],i,this));return o};if(!Array.prototype.filter)Array.prototype.filter=function(f){var o=[],i;for(i=0;i<this.length;i++)if(f(this[i],i,this))o.push(this[i]);return o};if(!String.prototype.trim)String.prototype.trim=function(){return this.replace(/^\s+|\s+$/g,"")};var self = this;
var cellParts = function (c) {
      var str = String(c == null ? '' : c);
      var RE = /!\[([^\]]*)\]\(([^)]+)\)/g;
      var parts = [];
      var pushText = function (t) {
        if (!t || !self.plain(t).trim()) return;
        parts.push({ isText: true, isImg: false, runs: self.runs(t.trim()) });
      };
      var last = 0, m;
      while ((m = RE.exec(str)) !== null) {
        pushText(str.slice(last, m.index));
        parts.push(self.figurePart(m[2], m[1]));
        last = m.index + m[0].length;
      }
      pushText(str.slice(last));
      return { parts };
    };

var view = function (blocks) { return (Array.isArray(blocks) ? blocks : []).map(function (b) {
      if (!b) return null;
      if (typeof b === 'string') return b.trim() ? textBlock(b) : null;
      if (b.type === 'image' && b.src) {
        var fp = self.figurePart(b.src, b.caption || '');
        fp.isTable = false;
        return fp;
      }
      if (b.type === 'table' && Array.isArray(b.rows) && b.rows.length) {
        return {
          isText: false, isImg: false, isTable: true,
          hasTitle: !!String(b.title || '').trim(), title: self.plain(b.title || ''),
          headers: (b.headers || []).map(function (h) { return ({ text: self.plain(h) }) }),
          rows: b.rows.map(function (r) { return ({ cells: (r || []).map(cellParts) }) })
        };
      }
      var t = (b.type === 'text' || !b.type) ? (b.value || '') : '';
      return String(t).trim() ? textBlock(t) : null;
    }).filter(Boolean) };
return { cellParts: cellParts, view: view };