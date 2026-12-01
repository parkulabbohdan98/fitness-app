import { Smartphone } from "lucide-react";

import type { Exercise } from "../api";

/** Як поставити камеру — аналіз розрахований на зйомку збоку. */
export default function CameraTip({ exercise }: { exercise?: Exercise }) {
  return (
    <aside className="card camera-tip" aria-label="Як поставити камеру">
      <div className="camera-tip-head">
        <Smartphone aria-hidden />
        <h2>Як поставити камеру</h2>
      </div>
      {exercise === "pushups" ? (
        <ol>
          <li>Телефон горизонтально, на підлозі, за 2–2,5 м збоку від тебе.</li>
          <li>Усе тіло в кадрі — від голови до стоп, разом із руками.</li>
          <li>Задня камера ширша за фронтальну — з нею вміститись легше.</li>
          <li>Не повертай телефон під час підходу.</li>
        </ol>
      ) : (
        <ol>
          <li>Збоку від тебе, на висоті приблизно пояса.</li>
          <li>Усе тіло в кадрі — від голови до стоп.</li>
          <li>Камера нерухома: постав телефон на опору.</li>
          <li>Добре освітлення, без яскравого вікна за спиною.</li>
        </ol>
      )}
    </aside>
  );
}
