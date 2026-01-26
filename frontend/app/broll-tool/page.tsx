import { BrollToolClient } from "./broll-tool-client";

export default function BrollToolPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">B-Roll Tool</h1>
        <p className="text-muted-foreground">
          Paste your transcript to find matching B-roll footage for each segment
        </p>
      </div>

      <BrollToolClient />
    </div>
  );
}
