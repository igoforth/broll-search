import { RouteModal } from "@/app/@modal/route-modal";
import { UploadClient } from "@/app/upload/upload-client";

export default function UploadModal() {
  return (
    <RouteModal
      title="Upload Videos"
      className="max-w-2xl max-h-[85vh] overflow-y-auto"
    >
      <UploadClient />
    </RouteModal>
  );
}
