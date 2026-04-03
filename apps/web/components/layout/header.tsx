import { UserButton } from "@clerk/nextjs";
import { UsageMeter } from "./usage-meter";

export function Header() {
  return (
    <header className="flex h-14 items-center justify-between border-b border-border px-6">
      <div className="flex items-center gap-2">
        <UsageMeter />
      </div>
      <UserButton />
    </header>
  );
}
