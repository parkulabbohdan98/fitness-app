// UI-кіт дизайн-системи: ті самі компоненти, що на дошці Components у docs/design-system.pen.
// Стилі — styles/components.css.

import { CircleAlert, CircleCheck, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, CSSProperties, ReactNode } from "react";
import { Link, type LinkProps } from "react-router-dom";

export type Tone = "ok" | "warn" | "error";

function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

// ---------- Кнопки ----------
export type ButtonKind = "primary" | "secondary" | "outline" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg";

interface ButtonLook {
  kind?: ButtonKind;
  size?: ButtonSize;
  block?: boolean;
  icon?: LucideIcon;
}

function buttonClass({ kind = "secondary", size = "md", block }: ButtonLook, extra?: string) {
  return cx("btn", `btn--${kind}`, size !== "md" && `btn--${size}`, block && "btn--block", extra);
}

export function Button({
  kind,
  size,
  block,
  icon: Icon,
  className,
  children,
  type = "button",
  ...rest
}: ButtonLook & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type={type} className={buttonClass({ kind, size, block }, className)} {...rest}>
      {Icon && <Icon aria-hidden />}
      {children}
    </button>
  );
}

export function ButtonLink({ kind, size, block, icon: Icon, className, children, ...rest }: ButtonLook & LinkProps) {
  return (
    <Link className={buttonClass({ kind, size, block }, className)} {...rest}>
      {Icon && <Icon aria-hidden />}
      {children}
    </Link>
  );
}

interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  icon: LucideIcon;
  label: string;
  accent?: boolean;
  small?: boolean;
}

export function IconButton({ icon: Icon, label, accent, small, className, type = "button", ...rest }: IconButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      className={cx("icon-btn", accent && "icon-btn--accent", small && "icon-btn--sm", className)}
      {...rest}
    >
      <Icon aria-hidden />
    </button>
  );
}

interface IconLinkProps extends LinkProps {
  icon: LucideIcon;
  label: string;
  small?: boolean;
}

export function IconLink({ icon: Icon, label, small, className, ...rest }: IconLinkProps) {
  return (
    <Link aria-label={label} title={label} className={cx("icon-btn", small && "icon-btn--sm", className)} {...rest}>
      <Icon aria-hidden />
    </Link>
  );
}

// ---------- Тег, чип, сегменти ----------
export function Tag({ tone, children }: { tone: Tone | "accent"; children: ReactNode }) {
  return <span className={`tag tag--${tone}`}>{children}</span>;
}

interface ChipProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  pressed?: boolean;
  icon?: LucideIcon;
  tone?: "ok";
}

export function Chip({ pressed, icon: Icon, tone, className, children, type = "button", ...rest }: ChipProps) {
  return (
    <button
      type={type}
      aria-pressed={pressed}
      className={cx("chip", tone && `chip--${tone}`, className)}
      {...rest}
    >
      {Icon && <Icon aria-hidden />}
      {children}
    </button>
  );
}

interface SegmentedProps<T extends string> {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}

export function Segmented<T extends string>({ label, value, options, onChange }: SegmentedProps<T>) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

// ---------- Сповіщення і статуси ----------
const ALERT_ICONS: Record<Tone, LucideIcon> = { ok: CircleCheck, warn: TriangleAlert, error: CircleAlert };

interface AlertProps {
  tone: Tone;
  title: ReactNode;
  children?: ReactNode;
  role?: "alert" | "status";
}

export function Alert({ tone, title, children, role }: AlertProps) {
  const Icon = ALERT_ICONS[tone];
  return (
    <div className={`alert alert--${tone}`} role={role}>
      <Icon aria-hidden />
      <strong>{title}</strong>
      {children && (typeof children === "string" ? <p>{children}</p> : children)}
    </div>
  );
}

export function StatusPill({ ready, children }: { ready: boolean; children: ReactNode }) {
  return <span className={cx("status-pill", ready ? "status-pill--ready" : "status-pill--wait")}>{children}</span>;
}

export function Progress({ value, label }: { value: number; label: string }) {
  const percent = Math.round(Math.min(Math.max(value, 0), 1) * 100);
  return (
    <div className="progress" role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
      <span style={{ width: `${percent}%` }} />
    </div>
  );
}

export function Spinner({ icon: Icon, size }: { icon?: LucideIcon; size?: number }) {
  return (
    <div className="spinner" aria-hidden style={size ? ({ "--size": `${size}px` } as CSSProperties) : undefined}>
      {Icon && <Icon />}
    </div>
  );
}

export function IconCircle({ icon: Icon, tone }: { icon: LucideIcon; tone?: "error" | "accent" }) {
  return (
    <div className={cx("icon-circle", tone && `icon-circle--${tone}`)} aria-hidden>
      <Icon />
    </div>
  );
}
