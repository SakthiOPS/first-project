import { useEffect, useRef } from "react";

/** Centralised keyboard shortcut manager used by the POS screen.
 *
 * Browsers/OS reserve some combinations (e.g. Ctrl+F, Ctrl+S, Ctrl+P, Ctrl+H, Ctrl+D, Ctrl+R, Ctrl+O).
 * We call preventDefault() where the browser allows it, but cannot guarantee it for every browser.
 * Every category also gets a safe Alt+number alternative (see posAlternatives) and can be clicked/tapped.
 * Inside text boxes the editing combos (Ctrl+C/V/X/A/Z/Y) always keep their normal meaning, so
 * "Ctrl+C = Cooking Essentials" and "Ctrl+V = Vegetables" fire anywhere except in other text boxes
 * (quantity, amount, customer); in the POS search/scan box they ARE the category shortcuts. */

export interface Shortcut {
  combo: string;
  description: string;
  handler: () => void;
}

const MODS = ["Ctrl", "Alt", "Shift"];
const TEXT_EDIT = new Set(["Ctrl+C", "Ctrl+V", "Ctrl+X", "Ctrl+A", "Ctrl+Z", "Ctrl+Y"]);

export function canonical(combo: string): string {
  const parts = combo.split("+").map((p) => p.trim()).filter(Boolean);
  const mods = MODS.filter((m) => parts.some((p) => p.toLowerCase() === m.toLowerCase()));
  const key = parts.find((p) => !MODS.some((m) => m.toLowerCase() === p.toLowerCase())) ?? "";
  return [...mods, key.length === 1 ? key.toUpperCase() : key].join("+");
}

export function comboFromEvent(e: KeyboardEvent): string {
  let key = e.key;
  if (e.code.startsWith("Digit")) key = e.code.slice(5);
  else if (e.code.startsWith("Key")) key = e.code.slice(3);
  else if (key === " ") key = "Space";
  const mods = [e.ctrlKey || e.metaKey ? "Ctrl" : "", e.altKey ? "Alt" : "", e.shiftKey ? "Shift" : ""].filter(Boolean);
  return canonical([...mods, key].join("+"));
}

function isEditable(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false;
  return el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName);
}

export function useShortcuts(shortcuts: Shortcut[], enabled = true) {
  const ref = useRef(shortcuts);
  ref.current = shortcuts;
  useEffect(() => {
    if (!enabled) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.repeat) return;
      const combo = comboFromEvent(e);
      const match = ref.current.find((s) => canonical(s.combo) === combo);
      if (!match) return;
      // While typing in a text box keep copy/paste/undo working - EXCEPT in the POS search/scan box
      // (data-pos-search), where Ctrl+C / Ctrl+V are category shortcuts. Ctrl+A/X/Z/Y always stay native.
      if (isEditable(e.target) && TEXT_EDIT.has(combo)) {
        const inSearch = e.target instanceof HTMLElement && e.target.hasAttribute("data-pos-search");
        if (!(inSearch && (combo === "Ctrl+C" || combo === "Ctrl+V"))) return;
      }
      e.preventDefault();
      e.stopPropagation();
      match.handler();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [enabled]);
}

/** Alt+1..9,0 for the first ten categories and Alt+Shift+1..9,0 for the next ten. */
export function posAlternatives(index: number): string | null {
  if (index < 0 || index >= 20) return null;
  const digit = String((index % 10) + 1 === 10 ? 0 : (index % 10) + 1);
  return index < 10 ? `Alt+${digit}` : `Alt+Shift+${digit}`;
}

export function printReceipt(format: "a4" | "80mm" | "58mm") {
  const style = document.createElement("style");
  style.textContent = format === "a4" ? "@page{size:A4;margin:0}" : `@page{size:${format} auto;margin:0}`;
  document.head.appendChild(style);
  window.print();
  setTimeout(() => style.remove(), 1000);
}
