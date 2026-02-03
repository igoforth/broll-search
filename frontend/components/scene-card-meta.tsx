import { Badge } from "@/components/ui/badge";
import { formatTime } from "@/lib/utils";

interface SceneCardMetaProps {
  videoFilename: string;
  sceneIndex: number;
  startTime: number;
  processingTags: string[];
  caption: string | null;
}

export function SceneCardMeta({
  videoFilename,
  sceneIndex,
  startTime,
  processingTags,
  caption,
}: SceneCardMetaProps) {
  return (
    <>
      <p className="text-sm font-medium truncate">{videoFilename}</p>
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <span>
          Scene {sceneIndex + 1} - {formatTime(startTime)}
        </span>
        {processingTags.length === 0 ? (
          <Badge variant="outline">Pending</Badge>
        ) : (
          processingTags.map((tag) => (
            <Badge key={tag} variant="secondary">
              {tag.charAt(0).toUpperCase() + tag.slice(1)}
            </Badge>
          ))
        )}
      </div>
      {caption && (
        <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
          {caption}
        </p>
      )}
    </>
  );
}
