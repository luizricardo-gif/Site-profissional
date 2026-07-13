/* ============================================================
   MAIN.JS — Interações leves da landing
   - Menu mobile (toggle)
   - Ano dinâmico no rodapé
   - Pequena mudança de estilo da navbar ao rolar
   ============================================================ */

(function () {
  'use strict';

  // ---------- Menu mobile ----------
  const toggle = document.getElementById('navToggle');
  const menu = document.querySelector('.nav__menu');

  if (toggle && menu) {
    toggle.addEventListener('click', () => {
      const isOpen = menu.classList.toggle('is-open');
      toggle.setAttribute('aria-expanded', String(isOpen));
      toggle.setAttribute('aria-label', isOpen ? 'Fechar menu' : 'Abrir menu');
    });

    // Fecha o menu ao clicar em um link (mobile)
    menu.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => {
        menu.classList.remove('is-open');
        toggle.setAttribute('aria-expanded', 'false');
      });
    });
  }

  // ---------- Ano dinâmico ----------
  const yearEl = document.getElementById('year');
  if (yearEl) yearEl.textContent = new Date().getFullYear();

  // ---------- Navbar com sombra sutil ao rolar ----------
  const nav = document.getElementById('nav');
  const onScroll = () => {
    if (!nav) return;
    if (window.scrollY > 8) {
      nav.style.boxShadow = '0 6px 24px rgba(13, 31, 28, 0.08)';
    } else {
      nav.style.boxShadow = 'none';
    }
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // ---------- Botão "Copiar cupom" ----------
  document.querySelectorAll('[data-copy-target]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const target = document.getElementById(btn.dataset.copyTarget);
      if (!target) return;
      const text = target.textContent.trim();
      try {
        await navigator.clipboard.writeText(text);
      } catch (err) {
        // Fallback: cria um textarea temporário
        const tmp = document.createElement('textarea');
        tmp.value = text;
        document.body.appendChild(tmp);
        tmp.select();
        try { document.execCommand('copy'); } catch (_) {}
        document.body.removeChild(tmp);
      }
      const original = btn.querySelector('span')?.textContent || 'Copiar';
      btn.classList.add('is-copied');
      if (btn.querySelector('span')) btn.querySelector('span').textContent = 'Copiado!';
      setTimeout(() => {
        btn.classList.remove('is-copied');
        if (btn.querySelector('span')) btn.querySelector('span').textContent = original;
      }, 1800);
    });
  });

  // ---------- LATTES — render timeline + filtros ----------
  const lattesTimeline = document.getElementById('lattesTimeline');
  const lattesUpdated  = document.getElementById('lattesUpdated');
  const lattesEmpty    = document.getElementById('lattesEmpty');
  const lattesFilters  = document.querySelectorAll('.lattes__filters .chip');

  if (lattesTimeline) {
    fetch('data/lattes.json')
      .then(r => r.ok ? r.json() : Promise.reject(r.statusText))
      .then(data => {
        // Junta todos os itens numa timeline única
        const items = [
          ...(data.publicacoes || []),
          ...(data.eventos     || []),
          ...(data.projetos    || []),
          ...(data.orientacoes || []),
        ].sort((a, b) => (b.ano || 0) - (a.ano || 0));

        if (lattesUpdated) {
          const d = new Date(data.ultima_coleta);
          lattesUpdated.textContent = d.toLocaleString('pt-BR', { dateStyle: 'long', timeStyle: 'short' });
        }

        const render = (filter) => {
          const filtered = filter === 'all' ? items : items.filter(i => i.tipo === filter);
          lattesTimeline.innerHTML = '';
          lattesEmpty.hidden = filtered.length > 0;
          filtered.forEach(it => {
            const li = document.createElement('li');
            li.className = 't-item';
            const metaParts = [];
            if (it.veiculo)  metaParts.push(`<strong>${escapeHtml(it.veiculo)}</strong>`);
            if (it.autores && it.autores.length) metaParts.push(escapeHtml(it.autores.slice(0, 3).join(', ')));
            if (it.local)    metaParts.push(escapeHtml(it.local));
            if (it.orientando) metaParts.push(`Orientando: <strong>${escapeHtml(it.orientando)}</strong>`);
            if (it.situacao) metaParts.push(escapeHtml(it.situacao));
            li.innerHTML = `
              <div class="t-item__head">
                <span class="t-item__type">${escapeHtml(it.subtipo || it.tipo)}</span>
                <span class="t-item__year">${escapeHtml(String(it.ano || '—'))}</span>
              </div>
              <h3 class="t-item__title">${escapeHtml(it.titulo || '—')}</h3>
              ${metaParts.length ? `<p class="t-item__meta">${metaParts.join(' · ')}</p>` : ''}
              ${it.descricao ? `<p class="t-item__desc">${escapeHtml(it.descricao)}</p>` : ''}
            `;
            lattesTimeline.appendChild(li);
          });
        };

        render('all');
        lattesFilters.forEach(btn => {
          btn.addEventListener('click', () => {
            lattesFilters.forEach(b => { b.classList.remove('is-active'); b.setAttribute('aria-selected', 'false'); });
            btn.classList.add('is-active');
            btn.setAttribute('aria-selected', 'true');
            render(btn.dataset.filter);
          });
        });
      })
      .catch(err => {
        lattesTimeline.innerHTML = `<li class="timeline__loading">Não foi possível carregar o Lattes agora. (${escapeHtml(String(err))})</li>`;
      });
  }

  // ---------- WHAT'S NEW? — destaque + resumo + timeline ----------
  const wnHero     = document.getElementById('wnHero');
  const wnWeek     = document.getElementById('wnWeek');
  const wnTimeline = document.getElementById('wnTimeline');
  const wnEmpty    = document.getElementById('wnEmpty');
  const wnChips    = document.querySelectorAll('.wn-chips .chip');
  const feedUpdated = document.getElementById('feedUpdated');
  const wnWeekCount = document.getElementById('wnWeekCount');

  if (wnHero) {
    fetch('data/feed.json')
      .then(r => r.ok ? r.json() : Promise.reject(r.statusText))
      .then(data => {
        if (feedUpdated && data.ultima_coleta) {
          const d = new Date(data.ultima_coleta);
          feedUpdated.textContent = d.toLocaleString('pt-BR', { dateStyle: 'long', timeStyle: 'short' });
        }

        // ---- 1. Destaque ----
        if (data.destaque) {
          const h = data.destaque;
          wnHero.hidden = false;
          const fmt = h.data ? new Date(h.data).toLocaleDateString('pt-BR', { day: '2-digit', month: 'long', year: 'numeric' }) : '';
          document.getElementById('wnHeroDate').textContent = fmt;
          document.getElementById('wnHeroTerm').textContent = h.termo || '';
          document.getElementById('wnHeroTitle').textContent = h.titulo || '';
          const meta = [h.revista, h.autores && h.autores.length ? h.autores.slice(0, 3).join(', ') : ''].filter(Boolean).join(' · ');
          document.getElementById('wnHeroMeta').textContent = meta;
          document.getElementById('wnHeroResumo').textContent = h.resumo || '';
          const tagsEl = document.getElementById('wnHeroTags');
          tagsEl.innerHTML = '';
          (h.tags || []).forEach(t => {
            const s = document.createElement('span');
            s.className = 'wn-hero__tag';
            s.textContent = t;
            tagsEl.appendChild(s);
          });
          const cta = document.getElementById('wnHeroCta');
          cta.href = h.url || '#';

          // "O que isso muda na prática" — primeira frase do resumo, se não vier pronto
          const implica = h.implicacao_pratica
            || (h.resumo ? `${capitalize(h.resumo.split('. ')[0] || '')}.` : '');
          document.getElementById('wnHeroImplica').textContent = implica;
        }

        // ---- 2. Resumo da semana: até 3 itens (excluindo o destaque) ----
        const allItems = data.itens || [];
        const weekItems = allItems.slice(0, 3);
        wnWeek.innerHTML = '';
        wnWeekCount.textContent = `${weekItems.length} ${weekItems.length === 1 ? 'item' : 'itens'}`;
        weekItems.forEach(it => wnWeek.appendChild(buildWeekCard(it)));

        // ---- 3. Timeline com filtro temporal ----
        let range = 7;
        const renderTimeline = () => {
          const now = Date.now();
          const filtered = allItems.filter(it => {
            if (range === 0) return true;
            if (!it.data) return false;
            const days = (now - new Date(it.data).getTime()) / 86400000;
            return days <= range;
          });

          wnTimeline.innerHTML = '';
          if (filtered.length === 0) {
            wnEmpty.hidden = false;
            return;
          }
          wnEmpty.hidden = true;
          filtered.forEach(it => wnTimeline.appendChild(buildTimelineItem(it)));
        };
        renderTimeline();

        wnChips.forEach(btn => {
          btn.addEventListener('click', () => {
            wnChips.forEach(b => { b.classList.remove('is-active'); b.setAttribute('aria-selected', 'false'); });
            btn.classList.add('is-active');
            btn.setAttribute('aria-selected', 'true');
            range = Number(btn.dataset.range);
            renderTimeline();
          });
        });
      })
      .catch(err => {
        wnTimeline.innerHTML = `<li class="wn-loading">Não foi possível carregar as novidades agora. (${escapeHtml(String(err))})</li>`;
      });
  }

  // Constrói um card do "Resumo da semana"
  function buildWeekCard(it) {
    const li = document.createElement('article');
    li.className = 'wn-card';
    const sourceClass = it.fonte === 'OpenEvidence' ? 'wn-card__source--oe' : '';
    li.innerHTML = `
      <div class="wn-card__head">
        <span class="wn-card__source ${sourceClass}">${escapeHtml(it.fonte)}</span>
        <span class="wn-card__rel">${escapeHtml(relTime(it.data))}</span>
      </div>
      <h3 class="wn-card__title"><a href="${escapeAttr(it.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(it.titulo)}</a></h3>
      <p class="wn-card__resumo">${escapeHtml(it.resumo || '')}</p>
    `;
    return li;
  }

  // Constrói um item da timeline
  function buildTimelineItem(it) {
    const li = document.createElement('li');
    li.className = 'wn-item';
    const sourceClass = it.fonte === 'OpenEvidence' ? 'wn-item__source--oe' : '';
    li.innerHTML = `
      <div class="wn-item__head">
        <span class="wn-item__rel">${escapeHtml(relTime(it.data))}</span>
        <span class="wn-item__source ${sourceClass}">${escapeHtml(it.fonte)}</span>
      </div>
      <h3 class="wn-item__title"><a href="${escapeAttr(it.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(it.titulo)}</a></h3>
      <p class="wn-item__resumo">${escapeHtml(it.resumo || '')}</p>
    `;
    return li;
  }

  // "Hoje", "Ontem", "Há 3 dias", "Há 2 semanas"...
  function relTime(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    if (isNaN(d)) return '';
    const diff = Math.floor((Date.now() - d.getTime()) / 86400000);
    if (diff < 0)  return 'Em breve';
    if (diff === 0) return 'Hoje';
    if (diff === 1) return 'Ontem';
    if (diff < 7)   return `Há ${diff} dias`;
    if (diff < 14)  return 'Há 1 semana';
    if (diff < 30)  return `Há ${Math.floor(diff / 7)} semanas`;
    if (diff < 365) return `Há ${Math.floor(diff / 30)} meses`;
    return `Há ${Math.floor(diff / 365)} anos`;
  }

  // ---------- PUBMED — estudos recentes por tema (ao vivo) ----------
  const wnPubmed      = document.getElementById('wnPubmed');
  const wnPubmedEmpty = document.getElementById('wnPubmedEmpty');
  const wnTopicInput  = document.getElementById('wnTopic');
  const wnTopicAll    = document.getElementById('wnTopicAll');

  // Constrói a query do PubMed. Sem tema = busca ampla (todos os
  // artigos dos últimos 60 dias, cobrindo qualquer especialidade).
  function buildPubmedQuery(topic) {
    const t = (topic || '').trim();
    if (!t || t.toLowerCase() === 'todas as áreas' || t.toLowerCase() === 'todas as areas') {
      return '("last 60 days"[dp])';
    }
    return `${t}[Title/Abstract] AND ("last 60 days"[dp])`;
  }

  async function loadPubmedNews(topic) {
    if (!wnPubmed) return;
    wnPubmed.innerHTML = '<li class="wn-loading">Carregando publicações recentes…</li>';
    wnPubmedEmpty.hidden = true;
    try {
      const term = encodeURIComponent(buildPubmedQuery(topic));
      const searchUrl = `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=${term}&retmode=json&retmax=6&sort=most+recent`;
      const searchRes = await fetch(searchUrl);
      const searchData = await searchRes.json();
      const ids = searchData.esearchresult && searchData.esearchresult.idlist;

      if (!ids || ids.length === 0) {
        wnPubmed.innerHTML = '';
        wnPubmedEmpty.hidden = false;
        return;
      }

      const summaryUrl = `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=${ids.join(',')}&retmode=json`;
      const summaryRes = await fetch(summaryUrl);
      const summaryData = await summaryRes.json();

      wnPubmed.innerHTML = '';
      ids.forEach(id => {
        const item = summaryData.result && summaryData.result[id];
        if (!item) return;
        const date = (item.pubdate || '').trim();
        const journal = item.fulljournalname || item.source || '';
        const title = item.title || 'Sem título';
        const authors = Array.isArray(item.authors)
          ? item.authors.map(a => a.name).filter(Boolean).slice(0, 3).join(', ')
              + (item.authors.length > 3 ? ' et al.' : '')
          : '';

        const li = document.createElement('li');
        li.className = 'wn-pubmed-item';
        li.innerHTML = `
          <div class="wn-pubmed-date">${escapeHtml(date)}</div>
          <div class="wn-pubmed-body">
            <h4><a href="https://pubmed.ncbi.nlm.nih.gov/${encodeURIComponent(id)}/" target="_blank" rel="noopener noreferrer">${escapeHtml(title)}</a></h4>
            ${journal ? `<div class="wn-pubmed-journal">${escapeHtml(journal)}</div>` : ''}
            ${authors ? `<div class="wn-pubmed-authors">${escapeHtml(authors)}</div>` : ''}
          </div>
        `;
        wnPubmed.appendChild(li);
      });

      if (!wnPubmed.children.length) wnPubmedEmpty.hidden = false;
    } catch (err) {
      const safe = escapeHtml(String((topic || '').toString()));
      wnPubmed.innerHTML = `<li class="wn-loading">Não foi possível carregar as notícias agora.
        <a href="https://pubmed.ncbi.nlm.nih.gov/?term=${encodeURIComponent(safe)}" target="_blank" rel="noopener noreferrer">Ver diretamente no PubMed</a>.</li>`;
    }
  }

  if (wnPubmed && wnTopicInput) {
    // Sem tema inicial = busca ampla em todas as áreas
    loadPubmedNews('');

    // Debounce leve para não martelar a API a cada tecla
    let topicTimer = null;
    wnTopicInput.addEventListener('input', () => {
      clearTimeout(topicTimer);
      topicTimer = setTimeout(() => loadPubmedNews(wnTopicInput.value), 350);
    });
    // Enter força busca imediata
    wnTopicInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        clearTimeout(topicTimer);
        loadPubmedNews(wnTopicInput.value);
      }
    });

    if (wnTopicAll) {
      wnTopicAll.addEventListener('click', () => {
        wnTopicInput.value = '';
        loadPubmedNews('');
        wnTopicInput.focus();
      });
    }
  }

  // ---------- helpers ----------
  function escapeHtml(s) {
    return String(s ?? '')
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#039;');
  }
  function escapeAttr(s) { return escapeHtml(s); }
  function capitalize(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : s; }
})();
