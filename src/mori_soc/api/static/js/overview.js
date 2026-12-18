// MORI 현황 블록 공용 (대시보드 홈 · 관리 콘솔 현황) — window.MoriOverview
// 예전엔 dashboard.js · console.js 에 같은 코드가 따로 있었다 (simplify 2차). ui-kit.js 다음, 페이지 스크립트 앞에 싣는다.
// 글자는 ui.ov.* 키 (api/_ui_kit.py UI_TEXT — 두 페이지 사전에 함께 들어감). 모든 사용자 데이터는 MoriUI.esc 를 거친다.
//
//   MoriOverview.create(o) → 현황 객체
//     o.cardLabel(key)       요약 카드 이름 (상세 모달 제목)
//     o.extraHostCols()      호스트 표 끝에 붙일 열 (콘솔: 마지막 경보)
//     o.activityLink(item)   최근 활동 한 줄 끝에 붙일 HTML (대시보드: Grafana 링크) — 없으면 ''
//     o.captions             {latest_status, risk_summary}: [키, 한국어] — 표 caption (페이지 섹션 제목 키)
//   현황 객체: hostCols() · alertCols() · vulnCols() · sourceCols() · ingestedCols() · openModal(...) · showDetail(key, details)
//              renderLatestStatus(el, items) · renderRiskSummary(el, items) · renderRecentActivity(el, items)
//   MoriOverview.hostCell(item) · collectorBadges(item) · sevRank(v) — 다른 표도 쓰는 칸
(function () {
  'use strict';
  var U = window.MoriUI, esc = U.esc, tt = U.t, fmt = U.fmtTime;

  /** 호스트 칸 — 색 없음, 두 번째 줄(host_id)은 .sub. 원본 도구 주소는 MoriUI.safeHref 를 통과할 때만 링크 (서버 값이라도 javascript: 등은 버림) */
  function hostCell(item) {
    var name = '<strong>' + esc(item.hostname || item.host_id || '-') + '</strong>';
    var href = U.safeHref(item.source_url);
    var head = href ? '<a href="' + esc(href) + '" target="_blank" rel="noopener noreferrer">' + name + '</a>' : name;
    return head + '<span class="sub">' + esc(item.host_id || '-') + '</span>';
  }
  /** 수집기 상태 + (오래됐으면) 하나 더. 정상(FRESH)은 따로 표시하지 않는다 */
  function collectorBadges(item) {
    return U.statusBadge('collector', item.status || 'unknown', { small: true }) + (item.is_stale ? ' ' + U.statusBadge('collector', 'stale', { small: true }) : '');
  }
  var HOST_STATUS_ORDER = { offline: 0, unknown: 1, stale: 1, online: 2 };   // 상태 정렬: 조치가 필요한 것부터
  var SEVERITY_ORDER = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3, INFO: 4, UNKNOWN: 5 };
  function sevRank(v) { var r = SEVERITY_ORDER[String(v || 'UNKNOWN').toUpperCase()]; return r == null ? 9 : r; }
  function col(name, ko) { return tt('ui.ov.col.' + name, ko); }
  function timeCell(k) { return function (r) { return esc(fmt(r[k])); }; }
  var hostNameCol = function () {
    return { key: 'hostname', label: col('host', '호스트'), sortable: true, primary: true, cls: 'ov-host', value: function (r) { return r.hostname || r.host_id; }, render: hostCell };
  };
  // 위험점수 — 서버가 정한 값만(열린 취약점 위험 매트릭스 점수 1~9 의 최댓값 + 등급). 취약점 탭과 같은 'N점 · 등급' 배지.
  // 0 = 열린 취약점 없음, null = 위험 열람 권한 없음('-').
  var riskCol = function () {
    return { key: 'risk_score', label: col('risk_score', '위험점수'), num: true, sortable: true, render: function (r) {
      if (r.risk_score == null) return '-';
      if (!r.risk_score || !r.risk_level) return esc(r.risk_score);
      return U.statusBadge('risk', r.risk_level, { small: true, label: r.risk_score + tt('ui.ov.risk_pt', '점') + ' · ' + U.statusLabel('risk', r.risk_level) });
    } };
  };
  function entityLabel(v) { return tt('ui.ov.entity.' + v, v || '-'); }

  function create(o) {
    o = o || {};
    var cardLabel = o.cardLabel || function (k) { return k; };
    var captions = o.captions || {};
    function caption(name, ko) { var c = captions[name]; return c ? tt(c[0], c[1]) : ko; }

    // 호스트 표 — 상세 모달(total_hosts · offline_hosts) · 호스트 최신 상태가 같이 쓴다
    function hostCols() {
      return [
        hostNameCol(),
        { key: 'status', label: col('status', '상태'), sortable: true, value: function (r) { var s = HOST_STATUS_ORDER[r.status]; return s == null ? 9 : s; },
          render: function (r) { return U.statusBadge('host', r.status || 'unknown', { small: true }); } },
        riskCol(),
        { key: 'last_seen_at', label: col('last_seen', '마지막 확인'), cls: 'muted nowrap', render: timeCell('last_seen_at') },
      ].concat(o.extraHostCols ? o.extraHostCols() : []);
    }
    // 경보 상세 — Triage 열은 뺐다 (알림 분류 화면이 따로 있다)
    function alertCols() {
      return [
        { key: 'observed_at', label: col('time', '시각'), sortable: true, cls: 'muted nowrap', render: timeCell('observed_at') },
        hostNameCol(),
        { key: 'owner', label: col('owner', '담당자'), render: function (r) { return esc(r.owner || '-'); } },
        { key: 'source', label: col('source', '소스'), render: function (r) { return U.chip(r.source || '-'); } },
        { key: 'severity', label: col('severity', '심각도'), sortable: true, value: function (r) { return sevRank(r.severity); },
          render: function (r) { return U.statusBadge('severity', r.severity, { small: true }); } },
        { key: 'message', label: col('message', '메시지'), render: function (r) { return '<span class="clip wide" title="' + esc(r.message || '') + '">' + esc(r.message || '-') + '</span>'; } },
      ];
    }
    function vulnCols() {
      return [
        { key: 'detected_at', label: col('detected', '탐지일'), sortable: true, cls: 'muted nowrap', render: timeCell('detected_at') },
        hostNameCol(),
        { key: 'owner', label: col('owner', '담당자'), render: function (r) { return esc(r.owner || '-'); } },
        { key: 'source', label: col('source', '소스'), render: function (r) { return U.chip(r.source || '-'); } },
        { key: 'cve', label: 'CVE', sortable: true, cls: 'mono nowrap', render: function (r) { return esc(r.cve || '-'); } },
        { key: 'package_name', label: col('package', '패키지'), render: function (r) { return esc(r.package_name || '-'); } },
        { key: 'plan_text', label: col('plan', '조치 계획'), render: function (r) {     // 글자 + .sub(목표일 · 작성자). 길면 CSS .clip, 전체는 title
          if (!r.plan_text) return '<span class="muted">' + esc(tt('ui.ov.plan_unset', '미설정')) + '</span>';
          var meta = [r.plan_target_date ? '~' + r.plan_target_date : '', r.plan_updated_by || ''].filter(Boolean).join(' · ');
          return '<span class="clip" title="' + esc(r.plan_text) + '">' + esc(r.plan_text) + '</span>' + (meta ? '<span class="sub">' + esc(meta) + '</span>' : '');
        } },
        { key: 'exception_until', label: col('exception', '조치 예외'), render: function (r) {
          if (!r.exception_until) return '<span class="muted">' + esc(tt('ui.ov.exception_none', '없음')) + '</span>';
          return '<span class="nowrap">~' + esc(r.exception_until) + '</span>'
            + (r.exception_reason ? '<span class="sub clip" title="' + esc(r.exception_reason) + '">' + esc(r.exception_reason) + '</span>' : '');
        } },
      ];
    }
    function sourceCols() {
      return [
        { key: 'source', label: col('source', '소스'), sortable: true, render: function (r) { return U.chip(r.source || '-'); } },
        { key: 'host_count', label: col('hosts', '호스트 수'), num: true, sortable: true },
        { key: 'status', label: col('status', '상태'), render: collectorBadges },
        { key: 'last_sync_at', label: col('last_sync', '마지막 동기화'), cls: 'muted nowrap', render: timeCell('last_sync_at') },
      ];
    }
    function ingestedCols() {
      return [
        { key: 'entity_type', label: col('entity', '종류'), render: function (r) { return esc(entityLabel(r.entity_type)); } },
        { key: 'count', label: col('count', '건수'), num: true, sortable: true },
      ];
    }

    // 요약 카드 상세 모달 — 공용 .ui-modal + MoriUI.table (정렬 · 쪽 나눔). 두 페이지 모두 같은 id(overview_modal*)
    var bound = false;
    // 화면에 보이는 요약 카드 순서 (사용자 설정으로 가린 카드는 건너뜀) — 패널의 이전/다음(↑/↓) (콘솔 Phase B)
    function cardKeys() {
      return Array.prototype.filter.call(document.querySelectorAll('[data-overview-key]'), function (b) { return b.getClientRects().length > 0; })
        .map(function (b) { return b.getAttribute('data-overview-key'); });
    }
    function openModal(title, description, columns, rows, emptyText, nav) {
      var dlg = document.getElementById('overview_modal');
      if (!dlg) return;
      var titleEl = document.getElementById('overview_modal_title'), copyEl = document.getElementById('overview_modal_copy');
      var bodyEl = document.getElementById('overview_modal_body');
      var asPanel = !!dlg._moriPanel;                 // /ui 는 슬라이드 패널(`overview`), 콘솔은 아직 <dialog> — 같은 id 로 둘 다 연다
      if (titleEl && !asPanel) titleEl.textContent = title;
      if (copyEl) {
        copyEl.removeAttribute('data-i18n');          // 언어 전환 때 applyI18n 이 기본 설명으로 되돌리지 않게
        copyEl.textContent = description;
      }
      if (!bound && !asPanel) {                       // ✕ 아이콘 · 바깥 클릭 닫기는 한 번만 붙인다 (패널은 부품이 맡음)
        bound = true;
        var x = document.getElementById('overview_modal_x');
        if (x && !x.firstChild) x.innerHTML = U.icon('nav_close');
        U.backdropClose(dlg, function () { dlg.close(); });
      }
      if (bodyEl) U.table(bodyEl, columns || [], { rows: rows || [], empty: emptyText, caption: title, mobile: 'cards' });
      if (asPanel) {
        document.querySelectorAll('dialog[open]').forEach(function (d) { try { d.close(); } catch (e) { /* 무시 */ } });   // 모달 안에서 패널을 열지 않는다
        nav = nav || {};
        U.panel.open(dlg._moriPanel.name, { title: title, onPrev: nav.prev || null, onNext: nav.next || null });
      } else U.showDialog(dlg);
    }
    // [열 함수, 설명 키 뒤, 설명 한국어, 빈 글자 키 뒤, 빈 글자 한국어]
    var DETAIL = {
      total_hosts: [hostCols, '현재 알려진 전체 호스트 목록입니다.', 'hosts', '표시할 호스트가 없습니다.'],
      offline_hosts: [hostCols, '즉시 확인이 필요한 offline 호스트 목록입니다.', 'hosts', '표시할 호스트가 없습니다.'],
      alerts_24h: [alertCols, '최근 24시간 high / critical alert 목록입니다.', 'alerts_24h', '최근 24시간 high / critical alert가 없습니다.'],
      critical_vulns: [vulnCols, '현재 critical 취약점 목록입니다.', 'critical_vulns', 'critical 취약점이 없습니다.'],
      sources_reporting: [sourceCols, '수집 기록이 있거나 호스트를 보고한 source 목록입니다.', 'sources', '표시할 source 상태가 없습니다.'],
      sources_healthy: [sourceCols, '보고 중인 source 가운데 최근 sync가 success이고 오래되지 않은 collector 목록입니다.', 'sources', '표시할 source 상태가 없습니다.'],
      ingested_records: [ingestedCols, '저장된 엔터티 타입별 레코드 수입니다.', 'ingested', '수집된 레코드가 없습니다.'],
    };
    /** 요약 카드 key 의 상세 모달. details = 서버 overview_details */
    function showDetail(key, details) {
      var items = details && Array.isArray(details[key]) ? details[key] : [];
      var d = DETAIL[key], descKey = d ? key : 'default';
      d = d || [ingestedCols, '선택한 카드의 상세 데이터입니다.', 'ingested', '수집된 레코드가 없습니다.'];
      var keys = cardKeys(), i = keys.indexOf(key);
      var nav = i < 0 ? {} : {
        prev: i > 0 ? function () { showDetail(keys[i - 1], details); } : null,
        next: i < keys.length - 1 ? function () { showDetail(keys[i + 1], details); } : null,
      };
      openModal(cardLabel(key), tt('ui.ov.desc.' + descKey, d[1]), d[0](), items, tt('ui.ov.empty.' + d[2], d[3]), nav);
    }

    function renderLatestStatus(el, items) {        // 호스트 최신 상태 — 상세 모달의 호스트 표와 같은 열
      if (!el) return;
      U.table(el, hostCols(), { rows: items || [], mobile: 'cards', emptyIcon: 'inbox', empty: tt('ui.ov.empty.host_data', '아직 호스트 데이터가 없습니다.'), caption: caption('latest_status', '호스트 최신 상태') });
    }
    function renderRiskSummary(el, items) {         // 호스트별 위험 요약
      if (!el) return;
      var sevSub = function (r) {
        return U.statusLabel('severity', 'CRITICAL') + ' ' + (r.critical_vuln_count == null ? 0 : r.critical_vuln_count) + ' · '
          + U.statusLabel('severity', 'HIGH') + ' ' + (r.high_vuln_count == null ? 0 : r.high_vuln_count);
      };
      U.table(el, [
        hostNameCol(),
        riskCol(),
        { key: 'alert_count_24h', label: col('alerts_24h', '경보 24h (전체 심각도)'), num: true, sortable: true },
        { key: 'critical_alert_count_24h', label: col('crit_alerts', '치명 경보'), num: true },
        { key: 'high_alert_count_24h', label: col('high_alerts', '높음 경보'), num: true },
        // .ov-vsum — 콘솔은 숫자 뒤 (치명 n · 높음 n) 를 한 줄로 (console.css)
        { key: 'vuln_count', label: col('vulns', '취약점'), num: true, cls: 'ov-vuln',
          render: function (r) { return esc(r.vuln_count == null ? 0 : r.vuln_count) + '<span class="sub ov-vsum">' + esc(sevSub(r)) + '</span>'; } },
      ], { rows: items || [], mobile: 'cards', emptyIcon: 'inbox', empty: tt('ui.ov.empty.risk_summary', '아직 위험 요약 데이터가 없습니다.'), caption: caption('risk_summary', '호스트별 위험 요약') });
    }
    function renderRecentActivity(el, items) {      // 최근 활동 — 공용 .ui-timeline
      if (!el) return;
      if (!items || !items.length) { el.innerHTML = U.empty(tt('ui.ov.empty.recent_activity', '아직 최근 활동 데이터가 없습니다.')); return; }
      el.innerHTML = '<ol class="ui-timeline">' + items.map(function (item) {
        var link = o.activityLink ? o.activityLink(item) : '';
        return '<li><div class="meta">' + esc(fmt(item.observed_at)) + ' · ' + U.chip(entityLabel(item.entity_type)) + ' ' + U.chip(item.source || '-')
          + (item.severity ? ' ' + U.statusBadge('severity', item.severity, { small: true }) : '') + ' · ' + esc(item.host_id || '-') + (link ? ' · ' + link : '') + '</div>'
          + '<div class="text">' + esc(item.summary) + '</div></li>';
      }).join('') + '</ol>';
    }

    return {
      hostCols: hostCols, alertCols: alertCols, vulnCols: vulnCols, sourceCols: sourceCols, ingestedCols: ingestedCols,
      openModal: openModal, showDetail: showDetail,
      renderLatestStatus: renderLatestStatus, renderRiskSummary: renderRiskSummary, renderRecentActivity: renderRecentActivity,
    };
  }

  window.MoriOverview = { create: create, hostCell: hostCell, collectorBadges: collectorBadges, sevRank: sevRank, entityLabel: entityLabel };
})();
