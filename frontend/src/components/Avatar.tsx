export default function Avatar({ name, src, size = 40 }: { name: string; src?: string | null; size?: number }) {
  const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("") || "?";
  const style = { width: size, height: size, fontSize: size * 0.4 };
  return src ? (
    <img src={src} alt={name} style={style} className="rounded-full border-2 border-white/80 object-cover shadow" />
  ) : (
    <span style={style} className="flex items-center justify-center rounded-full border-2 border-white/80 bg-nisha-yellow font-display font-bold text-nisha-green-dark shadow">{initials}</span>
  );
}
