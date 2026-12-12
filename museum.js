(function () {
  const config = window.CONFIG || {};
  const startIso = config.start || "2026-08-28";
  const phrase = config.phrase || "你的呢";
  const realDays = ((window.MUSEUM && window.MUSEUM.days) || [])
    .filter((day) => day && day.date && (day.letter || (day.photos || []).length))
    .slice()
    .sort((a, b) => a.date.localeCompare(b.date));

  const preview = realDays.length === 0;
  const days = preview ? sampleDays() : realDays;
  const startUtc = utcDay(startIso);

  const gate = document.getElementById("gate");
  const museum = document.getElementById("museum");
  const wall = document.getElementById("wall");
  const flip = document.getElementById("flip");
  const flipCard = document.getElementById("flip-card");
  const paper = document.getElementById("paper");
  const spine = document.getElementById("spine");
  const desk = document.getElementById("desk");

  let letterIndex = 0;
  const letters = days.filter((day) => day.letter);
  const opened = new Set();

  runClocks();
  document.getElementById("since").textContent = sinceLine();
  document.getElementById("preview-note").hidden = !preview;
  buildWall();
  buildSpine();
  buildDesk();

  document.querySelectorAll(".gate-form").forEach((form) => {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const input = form.querySelector("input");
      const error = form.querySelector(".gate-error");
      const written = normalize(input.value);
      if (!written) {
        say(form, error, input, "先写一句话，再进去。");
        return;
      }
      if (written !== normalize(phrase)) {
        say(form, error, input, "这句话还不对。再写一次。");
        return;
      }
      if (gate.classList.contains("is-leaving")) return;
      startScore();
      enterFullscreen();
      gate.classList.add("is-leaving");
      window.scrollTo(0, 0);
      museum.hidden = false;
      museum.classList.add("is-arriving");
      document.title = "北京 · 纽约";
      setTimeout(() => {
        gate.hidden = true;
        gate.classList.remove("is-leaving");
      }, 1400);
    });
  });

  armMotion();

  document.querySelectorAll(".room").forEach((button) => {
    button.addEventListener("click", () => {
    openRoom(button.dataset.room);
    });
  });

  document.getElementById("back").addEventListener("click", () => {
    closePhoto();
    closeLetter();
    closePhotoIntro();
    document.getElementById("pick").hidden = false;
    placeJump();
    document.getElementById("bar").hidden = true;
    document.getElementById("view-wall").hidden = true;
    document.getElementById("view-letters").hidden = true;
  });

  document.querySelectorAll(".choice").forEach((button) => {
    button.addEventListener("click", () => openRoom(button.dataset.room));
  });

  const seenRooms = new Set();

  function noteRoom(room) {
    if (room !== "letters" && room !== "wall") return;
    seenRooms.add(room);
    placeJump();
  }

  function placeJump() {
    const jump = document.getElementById("encore-jump");
    const pick = document.getElementById("pick");
    const intro = document.getElementById("photo-intro");
    if (!jump) return;
    const ready = seenRooms.has("letters") && seenRooms.has("wall");
    const onPick = pick && !pick.hidden && !(intro && !intro.hidden);
    if (!ready || !onPick) {
      jump.hidden = true;
      jump.classList.remove("is-floating");
      if (pick) pick.appendChild(jump);
      return;
    }
    jump.hidden = false;
    jump.classList.remove("is-floating");
    pick.appendChild(jump);
  }

  function buildSnow() {
    const snow = document.getElementById("snow");
    if (!snow || snow.childElementCount) return;
    for (let i = 0; i < 42; i += 1) {
      const flake = document.createElement("span");
      const size = 2 + Math.random() * 5;
      flake.className = "flake";
      flake.style.left = `${Math.random() * 100}%`;
      flake.style.top = `${Math.random() * 100}%`;
      flake.style.width = `${size}px`;
      flake.style.height = `${size}px`;
      flake.style.opacity = `${0.35 + Math.random() * 0.55}`;
      flake.style.animationDuration = `${11 + Math.random() * 14}s`;
      flake.style.animationDelay = `${-Math.random() * 18}s`;
      flake.style.setProperty("--drift", `${-36 + Math.random() * 72}px`);
      snow.appendChild(flake);
    }
  }

  function openEncore() {
    closePhoto();
    closeLetter();
    closePhotoIntro();
    document.getElementById("encore-jump").hidden = true;
    buildSnow();
    const page = document.getElementById("encore");
    page.hidden = false;
    page.classList.remove(
      "is-in",
      "is-a",
      "is-a-out",
      "is-b",
      "is-b-out",
      "is-c",
      "is-c-out",
      "is-d",
      "is-d-out",
      "is-code",
      "is-still"
    );
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.requestAnimationFrame(() => {
      page.classList.add("is-in");
      if (reduced) {
        page.classList.add("is-code");
        return;
      }
      window.setTimeout(() => page.classList.add("is-a"), 400);
      window.setTimeout(() => page.classList.add("is-a-out"), 4600);
      window.setTimeout(() => page.classList.add("is-b"), 6800);
      window.setTimeout(() => page.classList.add("is-b-out"), 11000);
      window.setTimeout(() => page.classList.add("is-c"), 13200);
      window.setTimeout(() => page.classList.add("is-c-out"), 20400);
      window.setTimeout(() => page.classList.add("is-d"), 22600);
      window.setTimeout(() => page.classList.add("is-d-out", "is-code"), 27800);
    });
  }

  document.getElementById("encore-jump").addEventListener("click", openEncore);

  function openRoom(room) {
    const wallView = document.getElementById("view-wall");
    const enteringWall = room === "wall" && wallView.hidden;
    if (room !== "wall") closePhotoIntro();
    document.getElementById("pick").hidden = true;
    document.getElementById("bar").hidden = false;
    document.querySelectorAll(".room").forEach((item) => {
      item.classList.toggle("is-on", item.dataset.room === room);
    });
    wallView.hidden = room !== "wall";
    document.getElementById("view-letters").hidden = room !== "letters";
    noteRoom(room);
    if (enteringWall) playPhotoIntro();
  }

  let introToken = 0;

  function givenPhotoCount() {
    let count = 0;
    realDays.forEach((day) => {
      (day.photos || []).forEach((photo) => {
        if (photo && photo.src) count += 1;
      });
    });
    return count;
  }

  function playPhotoIntro() {
    const intro = document.getElementById("photo-intro");
    const last = document.getElementById("photo-intro-last");
    const token = ++introToken;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    last.textContent = "其实我们已经有了1444张了";
    intro.hidden = false;
    intro.classList.remove("is-in", "is-gone", "is-next", "is-mid", "is-last", "is-out");
    const step = (name) => () => {
      if (token !== introToken) return;
      intro.classList.add(name);
    };
    if (reduced) {
      step("is-in")();
      step("is-gone")();
      step("is-next")();
      step("is-mid")();
      step("is-last")();
    } else {
      window.setTimeout(step("is-in"), 400);
      window.setTimeout(step("is-gone"), 4600);
      window.setTimeout(step("is-next"), 6800);
      window.setTimeout(step("is-mid"), 11000);
      window.setTimeout(step("is-last"), 13200);
    }
    const hold = reduced ? 1800 : 18600;
    const fade = reduced ? 200 : 1200;
    window.setTimeout(() => {
      if (token !== introToken) return;
      intro.classList.add("is-out");
      window.setTimeout(() => {
        if (token !== introToken) return;
        intro.hidden = true;
        intro.classList.remove("is-in", "is-gone", "is-next", "is-mid", "is-last", "is-out");
        placeJump();
      }, fade);
    }, hold);
  }

  function closePhotoIntro() {
    introToken += 1;
    const intro = document.getElementById("photo-intro");
    if (!intro) return;
    intro.hidden = true;
    intro.classList.remove("is-in", "is-gone", "is-next", "is-mid", "is-last", "is-out");
  }

  wall.addEventListener("click", (event) => {
    const shot = event.target.closest(".shot, .placeholder");
    if (!shot) return;
    openPhoto(shot.dataset.date, Number(shot.dataset.index));
  });

  flip.addEventListener("click", (event) => {
    if (event.target === flip) closePhoto();
  });
  const flipFront = document.getElementById("flip-front");
  const flipBack = document.getElementById("flip-back");
  const flipHint = document.getElementById("flip-hint");
  flipFront.addEventListener("click", (event) => {
    event.stopPropagation();
    togglePhotoNote();
  });
  flipBack.addEventListener("click", (event) => {
    const toLetter = event.target.closest("[data-open-letter]");
    if (toLetter) {
      event.stopPropagation();
      closePhoto();
      goRoom("letters");
      const index = letters.findIndex((day) => day.date === toLetter.dataset.openLetter);
      if (index >= 0) showLetter(index);
      return;
    }
    event.stopPropagation();
    togglePhotoNote();
  });
  if (flipHint) {
    flipHint.addEventListener("click", (event) => {
      event.stopPropagation();
      togglePhotoNote();
    });
  }

  spine.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    showLetter(Number(button.dataset.index));
  });

  desk.addEventListener("click", (event) => {
    const button = event.target.closest(".env");
    if (!button) return;
    showLetter(Number(button.dataset.index), true);
  });

  paper.addEventListener("click", (event) => {
    if (event.target.closest("[data-close-letter]")) closeLetter();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closePhoto();
  });

  document.body.addEventListener("pointermove", (event) => {
    const x = event.clientX / window.innerWidth - 0.5;
    const y = event.clientY / window.innerHeight - 0.5;
    document.body.style.setProperty("--tilt-y", `${(x * 5).toFixed(2)}deg`);
    document.body.style.setProperty("--tilt-x", `${(-y * 3.5).toFixed(2)}deg`);
  });

  function buildWall() {
    const photos = [];
    days.forEach((day) => {
      (day.photos || []).forEach((photo, index) => {
        photos.push({ ...photo, date: day.date, index });
      });
    });
    if (!photos.length) {
      wall.innerHTML = '<p class="empty-room">截屏放进 photos 文件夹，运行 build.py 之后会出现在这里。</p>';
      return;
    }
    const rows = [[], [], []];
    photos.forEach((photo, index) => rows[index % 3].push(photo));
    const pace = [2.6, 3.1, 2.3];
    wall.innerHTML = rows
      .filter((row) => row.length)
      .map((row, index) => {
        const once = row.map(shotHtml).join("");
        const seconds = Math.round(Math.max(96, row.length * pace[index]));
        return `<div class="row"><div class="row-track" style="animation-duration:${seconds}s">${once}${once}</div></div>`;
      })
      .join("");
  }

  function shotHtml(photo) {
    const label = `${monthDay(photo.date)} · 第${dayNumber(photo.date)}天`;
    if (!photo.src) {
      const note = photo.note ? escapeHtml(photo.note) : "";
      return `<button type="button" class="placeholder" data-date="${photo.date}" data-index="${photo.index}" style="--hue:${photo.hue}"><em>${note}</em><span>${label}</span></button>`;
    }
    return `<button type="button" class="shot" data-date="${photo.date}" data-index="${photo.index}"><img src="${photo.thumb || photo.src}" alt="" loading="lazy" decoding="async"><span>${label}</span></button>`;
  }

  function openPhoto(date, index) {
    const day = days.find((item) => item.date === date);
    const photo = day && day.photos[index];
    if (!photo) return;
    const front = document.getElementById("flip-front");
    const back = document.getElementById("flip-back");
    const hint = document.getElementById("flip-hint");
    const note = (photo.note || "").trim();
    const letterLink = day.letter
      ? `<button type="button" class="back-link" data-open-letter="${date}">这天的信</button>`
      : "";
    back.innerHTML =
      `<p class="back-note">${escapeHtml(note || "这张还没有写字")}</p>` +
      `<p class="back-date">第 ${dayNumber(date)} 天 · ${monthDay(date)}</p>` +
      letterLink;
    if (photo.src) {
      front.innerHTML = `<img src="${photo.src}" alt="">`;
      flipCard.classList.remove("is-note");
      if (hint) hint.textContent = "再点照片，看这张的字";
    } else {
      front.innerHTML = "";
      flipCard.classList.add("is-note");
      if (hint) hint.textContent = "再点文本框，回到照片";
    }
    flip.hidden = false;
    wall.classList.add("is-paused");
  }

  function togglePhotoNote() {
    const hint = document.getElementById("flip-hint");
    const showNote = !flipCard.classList.contains("is-note");
    flipCard.classList.toggle("is-note", showNote);
    if (hint) {
      hint.textContent = showNote ? "再点文本框，回到照片" : "再点照片，看这张的字";
    }
  }

  function closePhoto() {
    flip.hidden = true;
    wall.classList.remove("is-paused");
    flipCard.classList.remove("is-note");
  }

  function buildSpine() {
    if (!letters.length) {
      spine.innerHTML = "";
      return;
    }
    spine.innerHTML = letters
      .map(
        (day, index) =>
          `<button type="button" data-index="${index}">${escapeHtml(letterParts(day).title)}</button>`
      )
      .join("");
  }

  function buildDesk() {
    const rows = letters.map((day, index) => {
      const parts = letterParts(day);
      const [, month, date] = day.date.split("-");
      const read = opened.has(day.date) ? " is-read" : "";
      return (
        '<button type="button" class="env' + read + '" data-index="' + index + '">' +
        '<span class="slip-day"><b>' + Number(date) + "</b><small>" + Number(month) + "月</small></span>" +
        '<span class="slip-title">' + escapeHtml(parts.title) + "</span>" +
        "</button>"
      );
    }).join("");
    desk.innerHTML = '<div class="pile">' + rows + "</div>";
  }

  function closeLetter() {
    document.getElementById("view-letters").classList.remove("is-open");
    paper.hidden = true;
    desk.querySelectorAll(".env").forEach((button) => button.classList.remove("is-pulling"));
    spine.querySelectorAll("button").forEach((button) => button.classList.remove("is-on"));
  }

  function showLetter(index, pull) {
    if (!letters.length) {
      paper.hidden = false;
      paper.innerHTML = '<p class="body">信写进 letters.md，一行日期标题，下面贴那一天的文字，然后运行 build.py。</p>';
      return;
    }
    letterIndex = (index + letters.length) % letters.length;
    const day = letters[letterIndex];
    const reveal = () => {
      opened.add(day.date);
      const thumbs = (day.photos || [])
        .map((photo, photoIndex) => {
          const inner = photo.src
            ? `<img src="${photo.thumb || photo.src}" alt="" loading="lazy" decoding="async">`
            : `<span class="mini placeholder" style="--hue:${photo.hue}"></span>`;
          return `<button type="button" data-date="${day.date}" data-index="${photoIndex}">${inner}</button>`;
        })
        .join("");
      const parts = letterParts(day);
      paper.hidden = false;
      document.getElementById("view-letters").classList.add("is-open");
      paper.innerHTML = `
        <button type="button" class="close-letter" data-close-letter aria-label="回到信封">←</button>
        <h2>${escapeHtml(parts.title)}</h2>
        <p class="day-no">${monthDay(day.date)} · 第 ${dayNumber(day.date)} 天</p>
        <p class="body">${escapeHtml(parts.body)}</p>
        ${thumbs ? `<div class="thumbs">${thumbs}</div>` : ""}
      `;
      paper.querySelectorAll(".thumbs button").forEach((button) => {
        button.addEventListener("click", () => {
          goRoom("wall");
          openPhoto(button.dataset.date, Number(button.dataset.index));
        });
      });
      spine.querySelectorAll("button").forEach((button) => {
        const item = letters[Number(button.dataset.index)];
        button.classList.toggle("is-on", Number(button.dataset.index) === letterIndex);
        button.classList.toggle("is-read", opened.has(item.date));
      });
      desk.querySelectorAll(".env").forEach((button) => {
        const item = letters[Number(button.dataset.index)];
        button.classList.toggle("is-read", opened.has(item.date));
      });
      paper.scrollTop = 0;
    };
    if (!pull) {
      reveal();
      return;
    }
    desk.querySelectorAll(".env").forEach((button) => button.classList.remove("is-pulling"));
    const env = desk.querySelector(`.env[data-index="${letterIndex}"]`);
    if (env) env.classList.add("is-pulling");
    window.setTimeout(reveal, 520);
  }

  function goRoom(room) {
    document.querySelector(`.room[data-room="${room}"]`).click();
  }

  function runClocks() {
    const hands = {
      bj: ["bj-hour", "bj-min"],
      ny: ["ny-hour", "ny-min"],
    };
    const nodes = {};
    Object.values(hands).flat().forEach((id) => {
      nodes[id] = document.getElementById(id);
    });
    const swing = document.getElementById("swing");
    if (swing) swing.style.animationDelay = "-" + (Date.now() % 2000) + "ms";

    const setZone = (zone, ids) => {
      const parts = Object.fromEntries(
        new Intl.DateTimeFormat("en-US", {
          timeZone: zone,
          hour: "numeric",
          minute: "numeric",
          second: "numeric",
          hourCycle: "h23",
        }).formatToParts(new Date()).map((part) => [part.type, Number(part.value)])
      );
      const hour = parts.hour % 12;
      nodes[ids[0]].style.setProperty("--hand", (hour * 30 + parts.minute * 0.5) + "deg");
      nodes[ids[1]].style.setProperty("--hand", (parts.minute * 6 + parts.second * 0.1) + "deg");
      const read = document.getElementById(ids[2]);
      if (read) {
        const pad = (n) => String(n).padStart(2, "0");
        read.textContent = pad(parts.hour) + ":" + pad(parts.minute);
      }
    };
    const tick = () => {
      setZone("Asia/Shanghai", [...hands.bj, "bj-read"]);
      setZone("America/New_York", [...hands.ny, "ny-read"]);
    };
    tick();
    setInterval(tick, 1000);
  }

  function sinceLine() {
    const n = dayNumber(todayIso());
    return `从 8 月 28 日起，第 ${n} 天`;
  }

  function dayNumber(iso) {
    return Math.round((utcDay(iso) - startUtc) / 86400000) + 1;
  }

  function letterParts(day) {
    const raw = String(day.letter || "").replace(/^\s+/, "");
    const match = raw.match(/^《([^》]*)》\s*/);
    if (!match) {
      return { title: monthDay(day.date), body: raw };
    }
    const inside = match[1].trim();
    return {
      title: inside ? `《${inside}》` : monthDay(day.date),
      body: raw.slice(match[0].length),
    };
  }

  function monthDay(iso) {
    const [, month, day] = iso.split("-");
    return `${Number(month)}月${Number(day)}日`;
  }

  function todayIso() {
    const now = new Date();
    const month = String(now.getMonth() + 1).padStart(2, "0");
    const day = String(now.getDate()).padStart(2, "0");
    return `${now.getFullYear()}-${month}-${day}`;
  }

  function utcDay(iso) {
    const [year, month, day] = iso.split("-").map(Number);
    return Date.UTC(year, month - 1, day);
  }

  function say(form, error, input, message) {
    document.querySelectorAll(".gate-form").forEach((item) => {
      const note = item.querySelector(".gate-error");
      if (!note || item === form) return;
      note.hidden = true;
      note.textContent = "";
    });
    error.hidden = false;
    error.textContent = message;
    input.setAttribute("aria-invalid", "true");
    gate.classList.remove("is-wrong");
    void gate.offsetWidth;
    gate.classList.add("is-wrong");
    input.focus();
  }

  function enterFullscreen() {
    const root = document.documentElement;
    const request =
      root.requestFullscreen ||
      root.webkitRequestFullscreen ||
      root.msRequestFullscreen;
    if (!request) return;
    Promise.resolve(request.call(root)).catch(() => {});
  }

  function startScore() {
    const audio = document.getElementById("score");
    const toggle = document.getElementById("score-toggle");
    const src = config.music;
    if (!audio || !toggle || !src || audio.dataset.armed === "1") return;
    audio.dataset.armed = "1";
    audio.loop = true;
    audio.volume = 0;
    audio.src = src;

    const show = (on) => {
      toggle.hidden = false;
      toggle.setAttribute("aria-pressed", on ? "true" : "false");
      toggle.setAttribute("aria-label", on ? "关掉音乐" : "打开音乐");
    };

    show(false);
    toggle.addEventListener("click", () => {
      if (!audio.paused) {
        audio.pause();
        show(false);
        return;
      }
      audio.volume = 0.4;
      audio.play().then(() => show(true)).catch(() => show(false));
    });

    audio.play().then(() => {
      show(true);
      const started = performance.now();
      const fade = () => {
        const t = Math.min(1, (performance.now() - started) / 1600);
        if (!audio.paused) audio.volume = 0.4 * t;
        if (t < 1 && !audio.paused) requestAnimationFrame(fade);
      };
      requestAnimationFrame(fade);
    }).catch(() => show(false));
  }

  function armMotion() {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) return;
    document.documentElement.classList.add("has-motion");
    const seen = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-in");
        seen.unobserve(entry.target);
      });
    }, { threshold: 0.2 });
    document.querySelectorAll(".reveal").forEach((section) => seen.observe(section));
    const words = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-on");
        words.unobserve(entry.target);
      });
    }, { rootMargin: "-42% 0px -42% 0px", threshold: 0 });
    document.querySelectorAll("#tagline .word").forEach((word, index) => {
      word.style.transitionDelay = `${index * 50}ms`;
      words.observe(word);
    });
  }

  function normalize(value) {
    return String(value || "").replace(/[\s\u3000，。！？、,.!?'"“”‘’~～?？]/g, "").toLowerCase();
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function sampleDays() {
    return [
      {
        date: "2026-08-28",
        letter: "示例。这一天的信会显示在这里。",
        photos: [
          { note: "笑", hue: "#6d5344" },
          { note: "(´▽`ʃ♡ƪ)", hue: "#3f4d5a" },
        ],
      },
      {
        date: "2026-09-12",
        letter: "示例。短一点也没关系。",
        photos: [
          { note: "想你", hue: "#5a4038" },
          { note: "晚安", hue: "#44515a" },
          { note: "嗯", hue: "#6a5a48" },
        ],
      },
      {
        date: "2026-11-02",
        letter: "示例。从微信里贴过来的原文会按你写下的换行留着。",
        photos: [{ note: "♡", hue: "#4d4458" }],
      },
    ];
  }
})();
