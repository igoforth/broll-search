import { UploadClient } from "@/app/upload/upload-client";

export default function UploadPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Upload Videos</h1>
      <UploadClient />
    </div>
  );
}
