/** Mockup furniture: the OS status bar of the 390×844 frame. Lives only in PhoneFrame. */
export function StatusBar() {
  return (
    <div className="flex flex-none items-center justify-between px-[26px] pt-4 text-note font-semibold text-ink">
      <span>9:41</span>
      <span className="flex items-center gap-[5px]">
        <span className="h-[9px] w-4 rounded-[2px] bg-ink/75" />
        <span className="h-[11px] w-[22px] rounded-[3px] border-[1.4px] border-ink/60" />
      </span>
    </div>
  );
}
