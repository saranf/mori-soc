// MORI 가벼운 마크다운 렌더러 공용 — window.MoriMarkdown.render(text) → HTML (Phase B)
// dashboard.js 의 renderMarkdownLite(가이드 탭)와 같은 규칙: 줄로 먼저 나누고 조각마다 escape(사용자 HTML 통과 없음),
// 링크는 MoriUI.safeHref 허용 목록, 인라인 style 없음(모양은 .ui-prose). 관리 콘솔 › 설정 › 가이드 편집의 미리보기 패널이 쓴다.
// 사용자 대시보드(dashboard.js renderMarkdownLite)도 이 파일을 쓴다 — 사본 없음(Phase B). 코드 블록 = [복사] + tabindex, 인용 = .ui-alert t-info
(function () {
  'use strict';
  function renderMarkdownLite(text, _depth) {
    const depth = _depth || 0;
    const T = (k, f) => (window.t ? window.t(k, f) : f);
    const esc = MoriUI.esc, icon = MoriUI.icon;
    // 링크 주소는 허용 목록(MoriUI.safeHref) — https?:// 와 상대 경로만, javascript: · data: · 제어 문자 · 역슬래시는 링크로 만들지 않는다
    const safeHref = MoriUI.safeHref;
    const BARE_URL = /https?:\/\/[^\s<>()"'`\u0000\u0080-\uffff]+/g;
    // 인라인: ① 코드 · 링크를 자리표시로 빼 둠 ② escape ③ **굵게** · *기울임* ④ 자리표시 되돌림
    function inline(src) {
      const keep = [];
      const hold = (html) => '\u0000' + (keep.push(html) - 1) + '\u0000';
      // 바깥 주소만 새 창으로 — 상대 경로는 같은 창
      const anchor = (href, label) => '<a href="' + esc(href) + '"' + (/^https?:/i.test(href) ? ' rel="noopener noreferrer" target="_blank"' : '') + '>' + label + '</a>';
      let s = String(src).replace(/\u0000/g, '');
      // 링크를 코드보다 먼저 — 주소 안의 `코드`가 자리표시로 바뀌어 href 가 깨지지 않게
      s = s.replace(/\[([^\]\n]+)\]\(([^)\s]+)\)/g, (m, label, href) => {
        const h = safeHref(href);
        return h ? hold(anchor(h, emph(esc(label)))) : m;
      });
      s = s.replace(/`([^`]+)`/g, (m, code) => hold('<code>' + esc(code) + '</code>'));
      s = s.replace(BARE_URL, (m) => {
        const tail = (m.match(/[.,;:!?]+$/) || [''])[0];        // 문장 끝 구두점은 링크에서 뺌
        const url = tail ? m.slice(0, -tail.length) : m;
        return hold(anchor(url, esc(url))) + tail;
      });
      s = emph(esc(s));
      // 링크 글자 안의 코드처럼 자리표시가 겹칠 수 있어 남지 않을 때까지(최대 3번) 되돌린다
      for (let n = 0; n < 3 && /\u0000\d+\u0000/.test(s); n++) s = s.replace(/\u0000(\d+)\u0000/g, (m, k) => keep[Number(k)] || '');
      return s.replace(/\u0000/g, '');
    }
    function emph(escaped) {
      return escaped
        .replace(/\*\*(?=\S)(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/(^|[^*\w])\*(?=[^\s*])([^*]*?[^\s*])\*(?!\*)/g, '$1<em>$2</em>');
    }

    const lines = String(text ?? '').replace(/\r\n?/g, '\n').split('\n');
    const out = [];
    let para = [];
    const flushPara = () => { if (para.length) { out.push('<p>' + para.map(inline).join('<br>') + '</p>'); para = []; } };
    const RE_FENCE = /^\s*(```+|~~~+)\s*([\w+#.-]*)\s*$/;
    const RE_HEAD = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/;
    const RE_HR = /^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/;
    const RE_LIST = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/;
    const RE_TABLE_SEP = /^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$/;
    const isTableRow = (l) => /^\s*\|.*\|\s*$/.test(l);
    const cells = (l) => {
      let s = l.trim().replace(/\u0001/g, '');
      if (s.startsWith('|')) s = s.slice(1);
      if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1);
      return s.replace(/\\\|/g, '\u0001').split('|').map((c) => c.trim().replace(/\u0001/g, '|'));   // '\|' 는 칸 안의 글자
    };
    // 목록 — 2칸 이상 들여쓴 항목은 바로 위 항목의 하위 목록(한 단계만)
    function renderList(items) {
      const kindOf = (it) => (it.task ? 'tasks' : it.ordered ? 'ol' : 'ul');
      const body = (it) => it.text.split('\n').map(inline).join('<br>');   // 들여쓴 이어지는 줄은 줄바꿈으로
      const li = (it) => {
        const kids = it.children.length ? renderGroups(it.children) : '';
        if (it.task) {
          return '<li data-done="' + (it.done ? '1' : '0') + '">' + icon(it.done ? 'status_success' : 'status_neutral')
            + '<span class="ui-sr-only">' + esc(it.done ? T('dash.guide.task_done', '완료') : T('dash.guide.task_todo', '할 일')) + '</span>'
            + '<span>' + body(it) + kids + '</span></li>';
        }
        return '<li>' + body(it) + kids + '</li>';
      };
      function renderGroups(list) {
        let html = '', i = 0;
        while (i < list.length) {
          const k = kindOf(list[i]);
          let j = i;
          while (j < list.length && kindOf(list[j]) === k) j++;
          const grp = list.slice(i, j);
          if (k === 'ol') {
            const start = grp[0].num;
            html += '<ol' + (start && start !== 1 ? ' start="' + start + '"' : '') + '>' + grp.map(li).join('') + '</ol>';
          } else {
            html += '<ul' + (k === 'tasks' ? ' class="tasks"' : '') + '>' + grp.map(li).join('') + '</ul>';
          }
          i = j;
        }
        return html;
      }
      return renderGroups(items);
    }

    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      // 펜스 코드 — 가장 먼저, 안쪽은 다른 규칙을 적용하지 않는다(닫히지 않으면 끝까지)
      const fm = line.match(RE_FENCE);
      if (fm) {
        flushPara();
        const mark = fm[1][0], lang = fm[2];
        const body = [];
        i++;
        while (i < lines.length && !new RegExp('^\\s*' + (mark === '`' ? '```+' : '~~~+') + '\\s*$').test(lines[i])) { body.push(lines[i]); i++; }
        i++;   // 닫는 펜스 건너뜀
        // 코드 블록 = 공용 MoriUI.code 모양([복사] 단추 — ui-kit 위임 리스너) + 키보드로 가로 스크롤(tabindex, axe scrollable-region-focusable)
        out.push('<div class="ui-code-wrap"><button type="button" class="ui-btn sm ghost" data-ui-copy>' + icon('action_copy') + '<span>' + esc(T('ui.copy', '복사')) + '</span></button>'
          + '<pre class="ui-code" tabindex="0"><code' + (lang ? ' data-lang="' + esc(lang) + '"' : '') + '>' + esc(body.join('\n')) + '</code></pre></div>');
        continue;
      }
      if (!line.trim()) { flushPara(); i++; continue; }
      const hm = line.match(RE_HEAD);
      if (hm) {
        flushPara();
        const lv = hm[1].length <= 2 ? 2 : hm[1].length === 3 ? 3 : 4;   // 문서 제목이 이미 h2 라 '#' 도 h2
        out.push('<h' + lv + '>' + inline(hm[2]) + '</h' + lv + '>');
        i++; continue;
      }
      if (RE_HR.test(line)) { flushPara(); out.push('<hr>'); i++; continue; }
      // 표 — '|…|' 다음 줄이 '|---|' 꼴일 때만
      if (isTableRow(line) && i + 1 < lines.length && RE_TABLE_SEP.test(lines[i + 1]) && lines[i + 1].includes('|')) {
        flushPara();
        const head = cells(line);
        const rows = [];
        i += 2;
        while (i < lines.length && isTableRow(lines[i])) { rows.push(cells(lines[i])); i++; }
        const th = head.map((c) => '<th scope="col">' + inline(c) + '</th>').join('');
        const tb = rows.map((r) => '<tr>' + head.map((_, k) => '<td>' + inline(r[k] ?? '') + '</td>').join('') + '</tr>').join('');
        out.push('<div class="ui-table-wrap" tabindex="0"><table class="ui-table"><thead><tr>' + th + '</tr></thead><tbody>' + tb + '</tbody></table></div>');
        continue;
      }
      // 인용 — 이어진 '>' 줄을 합쳐 안쪽을 다시 렌더(깊이 제한)
      if (/^\s{0,3}>/.test(line)) {
        flushPara();
        const inner = [];
        while (i < lines.length && /^\s{0,3}>/.test(lines[i])) { inner.push(lines[i].replace(/^\s{0,3}>\s?/, '')); i++; }
        // 인용(ISMS 기준 인용 등) = 공용 안내 띠 모양(.ui-alert t-info) — 포인트 색 왼쪽 막대 상자를 따로 두지 않는다
        out.push('<blockquote class="ui-alert t-info">' + icon('status_info') + '<div class="body">' + (depth < 3 ? renderMarkdownLite(inner.join('\n'), depth + 1) : '<p>' + inner.map(inline).join('<br>') + '</p>') + '</div></blockquote>');
        continue;
      }
      const lm = line.match(RE_LIST);
      if (lm) {
        flushPara();
        const items = [];
        while (i < lines.length) {
          const l = lines[i];
          const m = l.match(RE_LIST);
          if (m && !RE_HR.test(l)) {
            const txt = m[3];
            const tk = txt.match(/^\[([ xX])\]\s+(.*)$/);
            const it = {
              ordered: /\d/.test(m[2]), num: parseInt(m[2], 10) || 1,
              task: !!tk, done: !!tk && tk[1] !== ' ', text: tk ? tk[2] : txt, children: [],
            };
            const parent = items[items.length - 1];
            if (m[1].replace(/\t/g, '  ').length >= 2 && parent) parent.children.push(it);
            else items.push(it);
            i++; continue;
          }
          // 들여쓴 이어지는 줄은 마지막 항목에 붙임 — 그 밖의 줄은 목록을 닫음
          if (l.trim() && /^\s{2,}/.test(l) && items.length && !RE_FENCE.test(l)) {
            const last = items[items.length - 1];
            const tgt = last.children.length ? last.children[last.children.length - 1] : last;
            tgt.text += '\n' + l.trim();
            i++; continue;
          }
          break;
        }
        out.push(renderList(items));
        continue;
      }
      para.push(line);
      i++;
    }
    flushPara();
    return out.join('\n');
  }
  window.MoriMarkdown = { render: function (text) { return renderMarkdownLite(text); } };
})();
