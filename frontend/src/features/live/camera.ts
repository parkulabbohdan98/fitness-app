export type Facing = "user" | "environment";

/** Камера телефона. Працює лише на localhost або HTTPS — інакше mediaDevices немає. */
export async function openCamera(facing: Facing): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("Камера недоступна: відкрий сайт через HTTPS або на localhost");
  }
  try {
    // 4:3, а не 16:9: на багатьох телефонах сенсор 4:3, і 16:9 — його обрізка, тобто вужчий кут огляду.
    // Для віджимань (тіло лежить уздовж кадру) кожен градус огляду важливий.
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: facing }, aspectRatio: { ideal: 4 / 3 }, width: { ideal: 1280 }, frameRate: { ideal: 30 } },
    });
    await widestZoom(stream);
    return stream;
  } catch (e) {
    const name = (e as DOMException).name;
    if (name === "NotAllowedError") throw new Error("Немає дозволу на камеру — дозволь доступ у налаштуваннях браузера");
    if (name === "NotFoundError" || name === "OverconstrainedError") throw new Error("Камеру не знайдено");
    throw new Error("Не вдалося увімкнути камеру");
  }
}

/** Найменший zoom, якщо камера його підтримує (на частині Android < 1 — ширококутна камера).
 *  Не вдалось — лишаємо як є: це лише покращення. */
async function widestZoom(stream: MediaStream) {
  const track = stream.getVideoTracks()[0];
  const zoom = (track?.getCapabilities?.() as { zoom?: { min: number } } | undefined)?.zoom;
  if (!track || !zoom || typeof zoom.min !== "number") return;
  try {
    await track.applyConstraints({ advanced: [{ zoom: zoom.min } as MediaTrackConstraintSet] });
  } catch {
    /* браузер не дав змінити zoom */
  }
}

/** Розмір кадру змінився посеред підходу (телефон повернули) — кути в пікселях уже рахуються неправильно. */
export function frameSizeChanged(start: { width: number; height: number }, video: { videoWidth: number; videoHeight: number }) {
  return video.videoWidth > 0 && (video.videoWidth !== start.width || video.videoHeight !== start.height);
}

/** Дзеркалити прев'ю, як звичне «дзеркало» в камері телефона: фронтальна камера й вебкамера ноутбука
 *  (вона не повідомляє facingMode, а «Задня» на ноутбуці ігнорується). Задню — ні. Запис не дзеркалиться. */
export function shouldMirror(stream: MediaStream | null): boolean {
  const track = stream?.getVideoTracks()[0];
  if (!track) return false;
  return track.getSettings().facingMode !== "environment";
}

export function stopStream(stream: MediaStream | null) {
  stream?.getTracks().forEach((t) => t.stop());
}
