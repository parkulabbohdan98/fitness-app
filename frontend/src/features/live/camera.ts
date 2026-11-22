export type Facing = "user" | "environment";

/** Камера телефона. Працює лише на localhost або HTTPS — інакше mediaDevices немає. */
export async function openCamera(facing: Facing): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("Камера недоступна: відкрий сайт через HTTPS або на localhost");
  }
  try {
    return await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: facing }, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 } },
    });
  } catch (e) {
    const name = (e as DOMException).name;
    if (name === "NotAllowedError") throw new Error("Немає дозволу на камеру — дозволь доступ у налаштуваннях браузера");
    if (name === "NotFoundError" || name === "OverconstrainedError") throw new Error("Камеру не знайдено");
    throw new Error("Не вдалося увімкнути камеру");
  }
}

export function stopStream(stream: MediaStream | null) {
  stream?.getTracks().forEach((t) => t.stop());
}
