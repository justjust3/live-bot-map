// Public, non-secret settings for the bot map. No tokens belong here.
window.BOT_MAP_CONFIG = Object.freeze({
  FEED_URL: "https://raw.githubusercontent.com/justjust3/live-bot-map/feed/status.json",
  DISPLAY_TZ: "Asia/Taipei",
  TZ_ABBR: "台北時間",
  POLL_MS: 5 * 60 * 1000,
  STALE_AFTER_MIN: 90,
  TITLE: "Jimmy 的 Bot 地圖"
});
