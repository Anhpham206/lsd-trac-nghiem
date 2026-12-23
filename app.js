(() => {
  const LETTERS = ["A", "B", "C", "D"];
  const data = window.QUIZ_DATA;

  if (!data || !Array.isArray(data.questions)) {
    alert("Không thể tải dữ liệu câu hỏi. Vui lòng kiểm tra file data/questions.js.");
    return;
  }

  const state = {
    selectedChapters: new Set(data.chapters.map((c) => c.id)),
    requestedCount: 20,
    quizQuestions: [],
    currentIndex: 0,
    answered: false,
    correctCount: 0,
    wrongCount: 0,
    history: [],
    reviewFilter: "all",
  };

  // Elements
  const homeScreen = document.getElementById("home-screen");
  const quizScreen = document.getElementById("quiz-screen");
  const resultScreen = document.getElementById("result-screen");

  const chapterListEl = document.getElementById("chapter-list");
  const toggleAllBtn = document.getElementById("toggle-all-btn");
  const selectedSummaryEl = document.getElementById("selected-summary");
  const countNoteEl = document.getElementById("count-note");
  const startBtn = document.getElementById("start-btn");

  const exitBtn = document.getElementById("exit-btn");
  const liveCorrectEl = document.getElementById("live-correct");
  const liveWrongEl = document.getElementById("live-wrong");
  const progressLabelEl = document.getElementById("progress-label");
  const chapterBadgeEl = document.getElementById("chapter-badge");
  const progressTrackEl = document.querySelector(".progress-track");
  const progressFillEl = document.getElementById("progress-fill");
  const questionTextEl = document.getElementById("question-text");
  const optionsListEl = document.getElementById("options-list");
  const feedbackBoxEl = document.getElementById("feedback-box");
  const feedbackStatusEl = document.getElementById("feedback-status");
  const explanationTextEl = document.getElementById("explanation-text");
  const nextBtn = document.getElementById("next-btn");

  const scoreRingEl = document.getElementById("score-ring");
  const resultPercentEl = document.getElementById("result-percent");
  const resultFractionEl = document.getElementById("result-fraction");
  const resultTitleEl = document.getElementById("result-title");
  const resultMessageEl = document.getElementById("result-message");
  const finalCorrectEl = document.getElementById("final-correct");
  const finalWrongEl = document.getElementById("final-wrong");
  const finalTotalEl = document.getElementById("final-total");
  const retryBtn = document.getElementById("retry-btn");
  const homeBtn = document.getElementById("home-btn");
  const reviewListEl = document.getElementById("review-list");
  const filterChips = Array.from(document.querySelectorAll(".filter-chip"));

  function shuffle(arr) {
    const copy = arr.slice();
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }

  function showScreen(target) {
    [homeScreen, quizScreen, resultScreen].forEach((el) => el.classList.remove("active"));
    target.classList.add("active");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function getAvailableQuestions() {
    return data.questions.filter((q) => state.selectedChapters.has(q.chapter));
  }

  function renderChapters() {
    chapterListEl.innerHTML = "";
    data.chapters.forEach((ch) => {
      const label = document.createElement("label");
      label.className = "chapter-item" + (state.selectedChapters.has(ch.id) ? " selected" : "");

      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = String(ch.id);
      checkbox.checked = state.selectedChapters.has(ch.id);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) {
          state.selectedChapters.add(ch.id);
        } else {
          state.selectedChapters.delete(ch.id);
        }
        label.classList.toggle("selected", checkbox.checked);
        updateHomeSummary();
      });

      const info = document.createElement("div");
      info.className = "chapter-info";

      const top = document.createElement("div");
      top.className = "chapter-top";

      const name = document.createElement("span");
      name.className = "chapter-name";
      name.textContent = ch.name;

      const count = document.createElement("span");
      count.className = "chapter-count";
      count.textContent = `${ch.count} câu`;

      top.append(name, count);

      const desc = document.createElement("p");
      desc.className = "chapter-desc";
      desc.textContent = ch.title;

      info.append(top, desc);
      label.append(checkbox, info);
      chapterListEl.appendChild(label);
    });

    updateHomeSummary();
  }

  function updateHomeSummary() {
    const allSelected = state.selectedChapters.size === data.chapters.length;
    toggleAllBtn.textContent = allSelected ? "Bỏ chọn tất cả" : "Chọn tất cả";

    const available = getAvailableQuestions().length;
    if (state.selectedChapters.size === 0) {
      selectedSummaryEl.textContent = "Vui lòng chọn ít nhất 1 chương để bắt đầu.";
      countNoteEl.hidden = true;
      startBtn.disabled = true;
      return;
    }

    const chNames = data.chapters
      .filter((c) => state.selectedChapters.has(c.id))
      .map((c) => c.name)
      .join(", ");
    selectedSummaryEl.textContent = `Đã chọn: ${chNames} (tổng ${available} câu hỏi khả dụng).`;
    startBtn.disabled = false;

    if (available < state.requestedCount) {
      countNoteEl.hidden = false;
      countNoteEl.textContent = `Lưu ý: Phạm vi đã chọn chỉ có ${available} câu (ít hơn ${state.requestedCount} câu). Bài test sẽ tự động lấy toàn bộ ${available} câu.`;
    } else {
      countNoteEl.hidden = true;
    }
  }

  function startQuiz() {
    const pool = getAvailableQuestions();
    if (pool.length === 0) return;
    const count = Math.min(state.requestedCount, pool.length);

    state.quizQuestions = shuffle(pool).slice(0, count);
    state.currentIndex = 0;
    state.answered = false;
    state.correctCount = 0;
    state.wrongCount = 0;
    state.history = [];

    liveCorrectEl.textContent = "0";
    liveWrongEl.textContent = "0";

    showScreen(quizScreen);
    renderQuestion();
  }

  function renderQuestion() {
    const q = state.quizQuestions[state.currentIndex];
    const total = state.quizQuestions.length;
    const num = state.currentIndex + 1;
    state.answered = false;

    progressLabelEl.textContent = `Câu ${num} / ${total}`;
    chapterBadgeEl.textContent = `Chương ${q.chapter}`;

    const pct = Math.round(((num - 1) / total) * 100);
    progressFillEl.style.width = `${pct}%`;
    progressTrackEl.setAttribute("aria-valuenow", String(pct));

    questionTextEl.textContent = `Câu ${num}: ${q.question}`;
    optionsListEl.innerHTML = "";

    q.options.forEach((optText, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "option-btn";
      btn.dataset.index = String(idx);

      const key = document.createElement("span");
      key.className = "option-key";
      key.textContent = LETTERS[idx] || String(idx + 1);

      const label = document.createElement("span");
      label.className = "option-label";
      label.textContent = optText;

      const icon = document.createElement("span");
      icon.className = "option-icon";
      icon.setAttribute("aria-hidden", "true");

      btn.append(key, label, icon);
      btn.addEventListener("click", () => handleAnswer(idx));
      optionsListEl.appendChild(btn);
    });

    feedbackBoxEl.hidden = true;
    feedbackBoxEl.className = "feedback-box";
    explanationTextEl.hidden = true;
    explanationTextEl.textContent = "";

    nextBtn.disabled = true;
    nextBtn.textContent = num === total ? "Xem kết quả →" : "Câu tiếp theo →";
  }

  function handleAnswer(selectedIndex) {
    if (state.answered) return;
    state.answered = true;

    const q = state.quizQuestions[state.currentIndex];
    const isCorrect = selectedIndex === q.correctIndex;

    if (isCorrect) {
      state.correctCount++;
      liveCorrectEl.textContent = String(state.correctCount);
    } else {
      state.wrongCount++;
      liveWrongEl.textContent = String(state.wrongCount);
    }

    state.history.push({
      question: q,
      selectedIndex,
      isCorrect,
    });

    const buttons = Array.from(optionsListEl.querySelectorAll(".option-btn"));
    buttons.forEach((btn, idx) => {
      btn.disabled = true;
      const iconEl = btn.querySelector(".option-icon");
      if (idx === q.correctIndex) {
        btn.classList.add("is-correct");
        iconEl.textContent = "✓";
      } else if (idx === selectedIndex && !isCorrect) {
        btn.classList.add("is-wrong");
        iconEl.textContent = "✕";
      } else {
        btn.classList.add("is-dimmed");
      }
    });

    const pct = Math.round(((state.currentIndex + 1) / state.quizQuestions.length) * 100);
    progressFillEl.style.width = `${pct}%`;
    progressTrackEl.setAttribute("aria-valuenow", String(pct));

    feedbackBoxEl.hidden = false;
    feedbackBoxEl.className = "feedback-box " + (isCorrect ? "correct" : "wrong");
    const correctLetter = LETTERS[q.correctIndex] || "";
    feedbackStatusEl.textContent = isCorrect
      ? "Chính xác! Làm tốt lắm."
      : `Chưa đúng. Đáp án đúng là ${correctLetter}. ${q.options[q.correctIndex]}`;

    if (q.explanation) {
      explanationTextEl.hidden = false;
      explanationTextEl.textContent = `Giải thích: ${q.explanation}`;
    }

    nextBtn.disabled = false;
    nextBtn.focus({ preventScroll: true });
  }

  function nextQuestion() {
    if (!state.answered) return;
    if (state.currentIndex + 1 < state.quizQuestions.length) {
      state.currentIndex++;
      renderQuestion();
    } else {
      renderResults();
    }
  }

  function renderResults() {
    const total = state.quizQuestions.length;
    const correct = state.correctCount;
    const wrong = state.wrongCount;
    const pct = total > 0 ? Math.round((correct / total) * 100) : 0;

    scoreRingEl.style.setProperty("--pct", `${pct}%`);
    resultPercentEl.textContent = `${pct}%`;
    resultFractionEl.textContent = `${correct} / ${total}`;
    finalCorrectEl.textContent = String(correct);
    finalWrongEl.textContent = String(wrong);
    finalTotalEl.textContent = String(total);

    if (pct >= 90) {
      resultTitleEl.textContent = "Xuất sắc!";
      resultMessageEl.textContent = "Kiến thức Lịch sử Đảng của bạn rất vững vàng. Cứ tiếp tục phát huy nhé!";
    } else if (pct >= 75) {
      resultTitleEl.textContent = "Làm bài rất tốt!";
      resultMessageEl.textContent = "Bạn đã nắm chắc phần lớn nội dung. Xem lại vài câu sai để đạt điểm tối đa.";
    } else if (pct >= 50) {
      resultTitleEl.textContent = "Đạt yêu cầu!";
      resultMessageEl.textContent = "Bạn đã có nền tảng khá ổn. Hãy ôn kỹ các câu sai bên dưới và thử lại đề mới.";
    } else {
      resultTitleEl.textContent = "Cần ôn tập thêm";
      resultMessageEl.textContent = "Đừng nản nhé! Xem lại đáp án từng câu sai và luyện tập thêm vài lượt là nhớ ngay.";
    }

    state.reviewFilter = "all";
    filterChips.forEach((chip) => {
      chip.classList.toggle("active", chip.dataset.filter === "all");
    });
    renderReviewList();
    showScreen(resultScreen);
  }

  function renderReviewList() {
    reviewListEl.innerHTML = "";
    const filtered = state.history.filter((item) => {
      if (state.reviewFilter === "wrong") return !item.isCorrect;
      if (state.reviewFilter === "correct") return item.isCorrect;
      return true;
    });

    if (filtered.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-review";
      empty.textContent =
        state.reviewFilter === "wrong"
          ? "Không có câu sai nào. Chúc mừng bạn!"
          : "Không có câu hỏi nào trong bộ lọc này.";
      reviewListEl.appendChild(empty);
      return;
    }

    filtered.forEach((item) => {
      const origIndex = state.history.indexOf(item) + 1;
      const q = item.question;
      const card = document.createElement("article");
      card.className = "review-item " + (item.isCorrect ? "correct" : "wrong");

      const meta = document.createElement("div");
      meta.className = "review-meta";
      meta.innerHTML = `<span>Câu ${origIndex} · Chương ${q.chapter}</span><span>${
        item.isCorrect ? "✓ Đúng" : "✕ Sai"
      }</span>`;

      const qEl = document.createElement("p");
      qEl.className = "review-q";
      qEl.textContent = q.question;

      card.append(meta, qEl);

      if (!item.isCorrect) {
        const userAns = document.createElement("p");
        userAns.className = "review-ans user-wrong";
        userAns.textContent = `Bạn chọn: ${LETTERS[item.selectedIndex]}. ${q.options[item.selectedIndex]}`;
        card.appendChild(userAns);
      }

      const rightAns = document.createElement("p");
      rightAns.className = "review-ans right-ans";
      rightAns.textContent = `Đáp án đúng: ${LETTERS[q.correctIndex]}. ${q.options[q.correctIndex]}`;
      card.appendChild(rightAns);

      if (q.explanation) {
        const expl = document.createElement("p");
        expl.className = "review-expl";
        expl.textContent = `Giải thích: ${q.explanation}`;
        card.appendChild(expl);
      }

      reviewListEl.appendChild(card);
    });
  }

  // Event listeners
  toggleAllBtn.addEventListener("click", () => {
    const allSelected = state.selectedChapters.size === data.chapters.length;
    if (allSelected) {
      state.selectedChapters.clear();
    } else {
      data.chapters.forEach((c) => state.selectedChapters.add(c.id));
    }
    renderChapters();
  });

  document.querySelectorAll('input[name="question-count"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      if (radio.checked) {
        state.requestedCount = Number(radio.value);
        updateHomeSummary();
      }
    });
  });

  startBtn.addEventListener("click", startQuiz);

  exitBtn.addEventListener("click", () => {
    if (state.history.length > 0 && state.history.length < state.quizQuestions.length) {
      const ok = confirm("Bạn có chắc muốn thoát bài làm hiện tại về trang chủ?");
      if (!ok) return;
    }
    showScreen(homeScreen);
  });

  nextBtn.addEventListener("click", nextQuestion);
  retryBtn.addEventListener("click", startQuiz);
  homeBtn.addEventListener("click", () => showScreen(homeScreen));

  filterChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      state.reviewFilter = chip.dataset.filter;
      filterChips.forEach((c) => c.classList.toggle("active", c === chip));
      renderReviewList();
    });
  });

  document.addEventListener("keydown", (e) => {
    if (!quizScreen.classList.contains("active")) return;
    if (!state.answered) return;
    if (e.key === "ArrowRight") {
      e.preventDefault();
      nextQuestion();
    } else if (e.key === "Enter" && e.target !== nextBtn) {
      e.preventDefault();
      nextQuestion();
    }
  });

  // Init
  renderChapters();
})();
