import type { InputHTMLAttributes } from "react";

/** Mobile number box: accepts digits only and never more than 10 (no +91, spaces, letters). */
export function PhoneInput(props: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      type="tel"
      inputMode="numeric"
      autoComplete="off"
      maxLength={10}
      pattern="[0-9]{10}"
      title="Enter exactly 10 digits"
      placeholder={props.placeholder ?? "10-digit mobile number"}
      onInput={(e) => {
        e.currentTarget.value = e.currentTarget.value.replace(/\D/g, "").slice(0, 10);
        props.onInput?.(e);
      }}
    />
  );
}

/** Person-name box: letters, spaces and . ' - only (numbers are removed as you type). */
export function NameInput(props: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      type="text"
      maxLength={props.maxLength ?? 80}
      title="Letters only"
      onInput={(e) => {
        e.currentTarget.value = e.currentTarget.value.replace(/[^\p{L} .'-]/gu, "");
        props.onInput?.(e);
      }}
    />
  );
}
