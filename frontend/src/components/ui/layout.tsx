// Шапки екранів, таб-бар і перемикач теми.

import { ChevronLeft, History, House, Moon, Sun } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

import { useTheme } from "../../theme";
import { IconButton, IconLink } from ".";

interface ScreenHeaderProps {
  /** Куди веде «назад»; без нього кнопки немає */
  back?: string;
  eyebrow?: string;
  title?: ReactNode;
  lead?: ReactNode;
  /** Праворуч від «назад» (дата, дії) */
  aside?: ReactNode;
}

/** Шапка вкладеного екрана: назад, підпис-«брова», великий заголовок, пояснення. */
export function ScreenHeader({ back, eyebrow, title, lead, aside }: ScreenHeaderProps) {
  return (
    <header className="screen-header">
      {(back || aside) && (
        <div className="screen-header-nav">
          {back ? <IconLink to={back} icon={ChevronLeft} label="Назад" /> : <span />}
          {aside}
        </div>
      )}
      {(eyebrow || title || lead) && (
        <div className="screen-header-copy">
          {eyebrow && <span className="eyebrow">{eyebrow}</span>}
          {title && <h1>{title}</h1>}
          {lead && <p>{lead}</p>}
        </div>
      )}
    </header>
  );
}

/** Шапка розділу верхнього рівня (Головна, Історія): підзаголовок, заголовок, перемикач теми. */
export function TopHeader({ sub, title }: { sub: string; title: string }) {
  return (
    <header className="top-header">
      <div>
        <p>{sub}</p>
        <h1>{title}</h1>
      </div>
      <ThemeToggle />
    </header>
  );
}

export function ThemeToggle() {
  const [theme, setTheme] = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <IconButton
      icon={theme === "dark" ? Sun : Moon}
      label={next === "light" ? "Світла тема" : "Темна тема"}
      onClick={() => setTheme(next)}
    />
  );
}

export function TabBar() {
  return (
    <nav className="tabbar" aria-label="Розділи">
      <NavLink to="/" end aria-label="Головна" title="Головна">
        <House aria-hidden />
      </NavLink>
      <NavLink to="/history" aria-label="Історія" title="Історія">
        <History aria-hidden />
      </NavLink>
    </nav>
  );
}
