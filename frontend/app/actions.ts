"use server";

import { revalidateTag } from "next/cache";

export async function revalidateStats() {
  revalidateTag("stats", "max");
}

export async function revalidateVideo(id: string) {
  revalidateTag(`video-${id}`, "max");
}

export async function revalidateVideos(ids?: string[]) {
  revalidateTag("videos", "max");
  if (ids) {
    for (const id of ids) {
      revalidateTag(`video-${id}`, "max");
    }
  }
}

export async function revalidateJob(id: string) {
  revalidateTag(`job-${id}`, "max");
}

export async function revalidateJobs(ids?: string[]) {
  revalidateTag("jobs", "max");
  if (ids) {
    for (const id of ids) {
      revalidateTag(`job-${id}`, "max");
    }
  }
}

export async function revalidateScene(id: string) {
  revalidateTag(`scene-${id}`, "max");
}

export async function revalidateScenes(ids?: string[]) {
  revalidateTag("scenes", "max");
  if (ids) {
    for (const id of ids) {
      revalidateTag(`scene-${id}`, "max");
    }
  }
}
