export default function Logo({ className = "h-12 w-12" }: { className?: string }) {
  return <img src="/brand/nisha-logo.png" alt="NISHA SUPERMARKET" className={`${className} object-contain`} />;
}
