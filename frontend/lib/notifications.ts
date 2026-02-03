export function requestNotificationPermission() {
  if (typeof window === "undefined" || !("Notification" in window)) return;
  if (Notification.permission === "default") {
    Notification.requestPermission();
  }
}

export function sendJobNotification(
  type: string,
  status: "completed" | "failed",
  error?: string,
) {
  if (typeof window === "undefined" || !("Notification" in window)) return;
  if (Notification.permission !== "granted") return;

  const label = type.charAt(0).toUpperCase() + type.slice(1);

  new Notification(
    status === "completed"
      ? `${label} job completed`
      : `${label} job failed`,
    {
      body:
        status === "failed" && error
          ? error
          : `${label} job finished successfully.`,
    },
  );
}
