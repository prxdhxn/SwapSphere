const swapNotice = document.getElementById("swap-notice");
const swapNoticeText = document.getElementById("swap-notice-text");
let noticeTimer;
let checkingNotices = false;

async function checkNotices() {
  window.clearTimeout(noticeTimer);
  if (document.hidden || checkingNotices) return;

  checkingNotices = true;
  try {
    const response = await fetch(swapNotice.dataset.summaryUrl, { redirect: "manual" });
    if (response.type === "opaqueredirect") {
      swapNotice.hidden = true;
      return;
    }
    if (response.ok) {
      const { latest } = await response.json();
      const text = latest || "";
      swapNotice.hidden = !text;
      if (text !== swapNoticeText.textContent) swapNoticeText.textContent = text;
    }
  } catch {
    // Check again after a temporary network failure.
  } finally {
    checkingNotices = false;
  }

  if (!document.hidden) noticeTimer = window.setTimeout(checkNotices, 5000);
}

document.addEventListener("visibilitychange", checkNotices);
checkNotices();
