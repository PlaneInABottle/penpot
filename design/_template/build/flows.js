/**
 * Prototype flows — template skeleton. One applyFlows() the runner calls
 * once after the build (never per pass). Same-page targets only: the API
 * stores a hollow destination for a cross-page navigate-to, so cross-page
 * journeys stay unwired until they are wired in the Penpot UI.
 * Idempotent: H.link replaces the same trigger+action; a flow is created
 * only when its name is absent on the page.
 */
function applyFlows() {
  const H = storage.H;
  const file = penpot.currentFile;
  const links = [];
  const errors = [];

  const NAV = (dest) => ({
    type: "navigate-to",
    destination: dest,
    animation: { type: "dissolve", duration: 300, easing: "ease-out" },
  });

  // {page, flow, start, links: [{shape, destBoard}]} — fill from brief.md.
  const ROUTES = [
    { page: "Page", flow: "main", start: "01-home", links: [] },
  ];

  const pageOf = (name) => file.pages.filter((p) => p.name === name)[0];
  const boardOf = (pg, name) => (pg.root.children || []).filter((c) => c.name === name)[0];
  const kidOf = (b, name) => (b.children || []).filter((c) => c.name === name)[0];

  ROUTES.forEach((route) => {
    try {
      const pg = pageOf(route.page);
      if (!pg) throw new Error("page not found: " + route.page);
      penpot.openPage(pg);
      const start = boardOf(pg, route.start);
      if (!start) throw new Error("start board not found: " + route.start);
      if (!(pg.flows || []).some((f) => f.name === route.flow)) pg.createFlow(route.flow, start);
      route.links.forEach((link) => {
        const shape = kidOf(start, link.shape);
        const dest = boardOf(pg, link.destBoard);
        if (!shape || !dest) throw new Error("link target missing: " + link.shape);
        const r = H.link(shape, "click", NAV(dest));
        links.push(route.flow + ": " + link.shape + " -> " + link.destBoard +
          " (replaced " + r.replaced + ")");
      });
    } catch (e) {
      errors.push(route.page + ": " + String((e && e.message) || e).slice(0, 200));
    }
  });

  return { flows: ROUTES.length, links: links.length, errors };
}

applyFlows();