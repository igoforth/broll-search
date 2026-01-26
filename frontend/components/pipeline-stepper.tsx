"use client";

import { cn } from "@/lib/utils";
import { Upload, FolderInput, MessageSquare, Database, Check } from "lucide-react";
import type { Stats } from "@/lib/types";

interface Step {
  id: string;
  label: string;
  description: string;
  icon: React.ElementType;
}

const steps: Step[] = [
  {
    id: "upload",
    label: "Upload",
    description: "Add videos to input folder",
    icon: Upload,
  },
  {
    id: "ingest",
    label: "Ingest",
    description: "Detect scenes & extract keyframes",
    icon: FolderInput,
  },
  {
    id: "caption",
    label: "Caption",
    description: "Generate descriptions with AI",
    icon: MessageSquare,
  },
  {
    id: "embed",
    label: "Embed",
    description: "Create searchable embeddings",
    icon: Database,
  },
];

function getCurrentStep(stats: Stats | null): number {
  if (!stats) return 0;

  // No videos yet - need to upload
  if (stats.total_videos === 0) return 0;

  // Have videos but no scenes - need to ingest
  if (stats.total_scenes === 0) return 1;

  // Have scenes but all pending - need to caption
  if (stats.scenes_pending === stats.total_scenes) return 2;

  // Some scenes captioned but not embedded - need to embed
  if (stats.scenes_complete < stats.total_scenes && stats.scenes_pending < stats.total_scenes) return 3;

  // All scenes complete
  if (stats.scenes_complete === stats.total_scenes && stats.total_scenes > 0) return 4;

  // Default to showing caption step if there are pending scenes
  if (stats.scenes_pending > 0) return 2;

  return 3;
}

export function PipelineStepper({ stats }: { stats: Stats | null }) {
  const currentStep = getCurrentStep(stats);

  return (
    <div className="w-full">
      <div className="flex items-center justify-between">
        {steps.map((step, index) => {
          const isComplete = index < currentStep;
          const isCurrent = index === currentStep;
          const Icon = step.icon;

          return (
            <div key={step.id} className="flex flex-1 items-center">
              <div className="flex flex-col items-center">
                <div
                  className={cn(
                    "flex h-10 w-10 items-center justify-center rounded-full border-2 transition-colors",
                    isComplete
                      ? "border-primary bg-primary text-primary-foreground"
                      : isCurrent
                      ? "border-primary bg-background text-primary"
                      : "border-muted bg-muted/50 text-muted-foreground"
                  )}
                >
                  {isComplete ? (
                    <Check className="h-5 w-5" />
                  ) : (
                    <Icon className="h-5 w-5" />
                  )}
                </div>
                <div className="mt-2 text-center">
                  <p
                    className={cn(
                      "text-sm font-medium",
                      isCurrent ? "text-primary" : isComplete ? "text-foreground" : "text-muted-foreground"
                    )}
                  >
                    {step.label}
                  </p>
                  <p className="text-xs text-muted-foreground hidden sm:block max-w-[100px]">
                    {step.description}
                  </p>
                </div>
              </div>
              {index < steps.length - 1 && (
                <div
                  className={cn(
                    "h-0.5 flex-1 mx-2",
                    index < currentStep ? "bg-primary" : "bg-muted"
                  )}
                />
              )}
            </div>
          );
        })}
      </div>
      {currentStep < 4 && (
        <p className="mt-4 text-sm text-center text-muted-foreground">
          {currentStep === 0 && "Upload videos to get started"}
          {currentStep === 1 && "Run Ingest to detect scenes"}
          {currentStep === 2 && "Run Caption to generate descriptions"}
          {currentStep === 3 && "Run Embed to enable search"}
        </p>
      )}
      {currentStep === 4 && (
        <p className="mt-4 text-sm text-center text-primary font-medium">
          Pipeline complete! Your videos are ready for search.
        </p>
      )}
    </div>
  );
}
