(() => {
  const app = window.Telegram && window.Telegram.WebApp;
  const auth = app && app.initData;
  const meta = document.querySelector('meta[name="api"]');
  const base = meta && meta.content;
  if (!auth || !base) return;
  const early = {};
  window.__early = early;
  const warm = (sources) => {
    for (const src of new Set(sources)) {
      if (!src) continue;
      const image = new Image();
      image.decoding = "async";
      image.src = src;
    }
  };
  const get = (path, then) => {
    const url = base + path;
    const reply = fetch(url, { headers: { Accept: "application/json", Authorization: "tma " + auth } })
      .then((response) => (response.ok ? response.json().then((body) => ({ status: response.status, body })) : null))
      .catch(() => null);
    early[url] = reply;
    if (then) reply.then((found) => found && then(found.body));
  };
  const faces = (page) =>
    warm(
      (page.items || [])
        .flatMap((thread) => [thread].concat(thread.replies || []).map((comment) => comment.author && comment.author.photo))
        .slice(0, 16),
    );
  const start = (app.initDataUnsafe && app.initDataUnsafe.start_param) || "";
  const module = (/^(?:module|diff)_([a-z2-7]{12})(?:_\d+)?$/.exec(start) || [])[1];
  const collection = (/^collection_([a-z2-7]{10})(?:_\d+)?$/.exec(start) || [])[1];
  const review = (/^admin_review_(\d+)$/.exec(start) || [])[1];
  get("/me", (me) => {
    if (!me.admin) return;
    if (module) get("/admin/modules/" + module + "/voters");
    if (collection) get("/admin/collections/" + collection + "/voters");
    const user = /^admin_user_(\d+)$/.exec(start);
    if (user) get("/admin/users?query=" + user[1]);
  });
  if (review) {
    get("/admin/reviews/" + review);
    get("/admin/reviews/" + review + "/diff");
  } else if (/^admin(?:_binds|_log)?$/.test(start)) {
    get("/admin/summary");
    get("/admin/reviews?state=pending&limit=50");
  }
  if (module) {
    get("/modules/" + module, (found) =>
      warm([found.icon, found.banner, found.owner && found.owner.photo].concat((found.coauthors || []).map((item) => item && item.photo))),
    );
    get("/modules/" + module + "/rating");
    get("/modules/" + module + "/revisions");
    get("/modules/" + module + "/comments?limit=20&offset=0", faces);
  } else if (collection) {
    get("/collections/" + collection, (found) =>
      warm([found.avatar, found.owner && found.owner.photo].concat((found.modules || []).slice(0, 8).map((item) => item.icon))),
    );
    get("/collections/" + collection + "/comments?limit=20&offset=0", faces);
    get("/collections/" + collection + "/history");
  }
})();
