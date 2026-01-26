"use server";

import { revalidateTag } from "next/cache";

export async function revalidateVideosList() {
  revalidateTag("videos-list", "max");
}

export async function revalidateVideo(id: string) {
  revalidateTag(`video-${id}`, "max");
}

export async function revalidateVideos(ids?: string[]) {
  revalidateTag("videos-list", "max");
  if (ids) {
    for (const id of ids) {
      revalidateTag(`video-${id}`, "max");
    }
  }
}

export async function revalidateScenes() {
  revalidateTag("scenes", "max");
}
