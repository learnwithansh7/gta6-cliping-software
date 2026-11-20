import collections
import logging
import re
import threading
import time
from typing import Any, Callable, Deque, Dict, List, Optional
import pytchat

logger = logging.getLogger("gta_clipper.live_chat")

# Common live stream chat hype words
LIVE_HYPE_KEYWORDS = [
    "lol", "lmao", "wtf", "omg", "no way", "w", "l", "dead", "rip",
    "bhai", "wait", "what", "bro", "bruh", "crazy", "insane", "omgggg",
    "hahaha", "haha", "kya", "arrey", "cheater", "legend", "goat",
    "holy shit", "sheesh", "pog", "poggers", "op", "oof"
]

# High-emotion gaming emojis
LIVE_HYPE_EMOJIS = ["😂", "🤣", "💀", "☠️", "😱", "🔥", "🤯", "🚨", "👏", "💥", "❤️", "🙌"]

def extract_video_id(url_or_id: str) -> str:
    """Extract 11-character YouTube video ID from various URL formats."""
    url_or_id = url_or_id.strip()
    if len(url_or_id) == 11 and re.match(r"^[A-Za-z0-9_-]{11}$", url_or_id):
        return url_or_id

    patterns = [
        r"(?:v=|\/live\/|\/embed\/|youtu\.be\/|\/v\/)([A-Za-z0-9_-]{11})",
        r"^([A-Za-z0-9_-]{11})$"
    ]
    for p in patterns:
        m = re.search(p, url_or_id)
        if m:
            return m.group(1)
    return url_or_id

class LiveChatMonitor:
    """
    Monitors a YouTube Live stream chat in real-time,
    tracking message velocity (MPS) and sentiment/hype spikes.
    """
    def __init__(
        self,
        video_id: str,
        on_spike: Optional[Callable[[Dict[str, Any]], None]] = None,
        sensitivity: float = 2.5,
        min_gap_seconds: float = 60.0
    ):
        self.video_id = extract_video_id(video_id)
        self.on_spike = on_spike
        self.sensitivity = max(1.5, sensitivity)
        self.min_gap_seconds = min_gap_seconds

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._chat: Optional[pytchat.LiveChat] = None

        # Message timestamps buffer (last 60s)
        self._msg_history: Deque[float] = collections.deque()
        self._recent_texts: Deque[str] = collections.deque(maxlen=100)

        # Time-series history for frontend charts (last 60 data points, 1 per second)
        self.chart_history: Deque[Dict[str, Any]] = collections.deque(maxlen=60)

        # Baseline & State tracking
        self.last_spike_time: float = 0.0
        self.current_mps: float = 0.0
        self.baseline_mps: float = 2.0
        self.total_messages_seen: int = 0
        self.last_error: Optional[str] = None

    def start(self) -> None:
        if self._running:
            return
        self.last_error = None
        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True, name=f"LiveChat-{self.video_id}")
        self._thread.start()
        logger.info(f"Live chat monitoring started for video ID: {self.video_id}")

    def stop(self) -> None:
        self._running = False
        if self._chat:
            try:
                self._chat.terminate()
            except Exception:
                pass
        logger.info(f"Live chat monitoring stopped for video ID: {self.video_id}")

    def is_alive(self) -> bool:
        return self._running and (self._thread.is_alive() if self._thread else False)

    def _monitor_loop(self) -> None:
        try:
            self._chat = pytchat.create(video_id=self.video_id, interruptable=False)
        except Exception as e:
            self.last_error = f"Failed to connect to live chat: {e}"
            logger.error(self.last_error)
            self._running = False
            return

        last_chart_tick = time.time()

        while self._running and self._chat.is_alive():
            try:
                now = time.time()
                # 1. Fetch new chat messages
                chat_data = self._chat.get()
                new_items = chat_data.items if chat_data else []

                for item in new_items:
                    msg_text = item.message or ""
                    self._msg_history.append(now)
                    self._recent_texts.append(msg_text)
                    self.total_messages_seen += 1

                # 2. Prune message history older than 60s
                cutoff_60s = now - 60.0
                while self._msg_history and self._msg_history[0] < cutoff_60s:
                    self._msg_history.popleft()

                # 3. Calculate metrics
                # Short window (last 6 seconds) for velocity
                cutoff_6s = now - 6.0
                recent_count = sum(1 for t in self._msg_history if t >= cutoff_6s)
                self.current_mps = round(recent_count / 6.0, 1)

                # Long window baseline (average over last 60s, min baseline 2.0)
                if len(self._msg_history) >= 5:
                    window_sec = max(10.0, now - self._msg_history[0])
                    avg_mps = len(self._msg_history) / window_sec
                    # Smooth baseline adaptation
                    self.baseline_mps = round(max(2.0, self.baseline_mps * 0.95 + avg_mps * 0.05), 1)

                # Velocity spike multiplier
                velocity_ratio = self.current_mps / max(1.0, self.baseline_mps)

                # 4. Hype word & emoji density in recent messages
                hype_count = 0
                sample_texts = list(self._recent_texts)[-25:]
                for txt in sample_texts:
                    low = txt.lower()
                    has_hype = any(hw in low for hw in LIVE_HYPE_KEYWORDS) or any(emo in txt for emo in LIVE_HYPE_EMOJIS)
                    if has_hype:
                        hype_count += 1

                hype_ratio = (hype_count / len(sample_texts)) if sample_texts else 0.0

                # 5. Check Spike Trigger Condition
                is_spike = False
                time_since_spike = now - self.last_spike_time

                # Trigger when velocity jumps significantly and chat contains hype/laughter
                if (
                    velocity_ratio >= self.sensitivity
                    and recent_count >= 8
                    and (hype_ratio >= 0.20 or self.current_mps >= 12.0)
                    and time_since_spike >= self.min_gap_seconds
                ):
                    is_spike = True
                    self.last_spike_time = now
                    logger.info(
                        f"[SPIKE DETECTED] Video {self.video_id}: MPS={self.current_mps} "
                        f"(baseline={self.baseline_mps}, ratio={velocity_ratio:.1f}x, hype={hype_ratio:.0%})"
                    )

                    if self.on_spike:
                        spike_info = {
                            "video_id": self.video_id,
                            "timestamp": now,
                            "mps": self.current_mps,
                            "baseline_mps": self.baseline_mps,
                            "velocity_ratio": round(velocity_ratio, 2),
                            "hype_ratio": round(hype_ratio, 2),
                            "recent_samples": sample_texts[-5:]
                        }
                        # Run callback in background thread so chat loop is never blocked
                        threading.Thread(target=self.on_spike, args=(spike_info,), daemon=True).start()

                # 6. Record time-series for chart every 1 second
                if now - last_chart_tick >= 1.0:
                    self.chart_history.append({
                        "time": time.strftime("%H:%M:%S", time.localtime(now)),
                        "mps": self.current_mps,
                        "baseline": self.baseline_mps,
                        "is_spike": is_spike
                    })
                    last_chart_tick = now

                # Sleep small interval before next poll
                time.sleep(0.5)

            except Exception as e:
                logger.warning(f"Error in live chat loop: {e}")
                time.sleep(1.0)

        self._running = False
        logger.info(f"Live chat loop ended for {self.video_id}")

    def get_status(self) -> Dict[str, Any]:
        """Return real-time telemetry for frontend charts."""
        return {
            "is_active": self.is_alive(),
            "video_id": self.video_id,
            "current_mps": self.current_mps,
            "baseline_mps": self.baseline_mps,
            "total_messages": self.total_messages_seen,
            "last_spike_time": self.last_spike_time,
            "last_error": self.last_error,
            "chart_data": list(self.chart_history)
        }
