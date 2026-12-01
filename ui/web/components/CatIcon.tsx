import { category } from "@/lib/categories";
import Icon from "./Icon";

/** A round icon in the colour of its category. */
export default function CatIcon({ name, size = 44 }: { name: string; size?: number }) {
  const c = category(name);
  return (
    <span className="cat-ic" style={{ ["--c" as string]: c.colour, width: size, height: size }}>
      <Icon name={c.icon} size={Math.round(size * 0.45)} />
    </span>
  );
}
