// Checks a photo on the member's own device, before it is sent. No AI and no
// server: it can tell that a photo is dark or blurry, not what is written on it.

export type Photo = { file: Blob; preview: string; problem?: string };

const LONGEST = 2000; // enough to read small print, and far below the size limit
const SMALLEST = 600;
// Measured on the sample documents: clear pages score 0.46 to 1.0 for sharpness,
// and pages blurred until the small print is hard to read score 0.25 or less.
const DARK = 70; // average brightness, 0 to 255
const BLURRY = 0.27; // how much neighbouring dots differ around the text, for the light there is

function sketch(source: CanvasImageSource, width: number, height: number) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const paint = canvas.getContext("2d", { willReadFrequently: true })!;
  paint.fillStyle = "#fff"; // a transparent picture gets a white page
  paint.fillRect(0, 0, width, height);
  paint.drawImage(source, 0, 0, width, height);
  return { canvas, paint };
}

/** Brightness, and sharpness of the busiest parts of the page. A form is mostly empty, so an average would hide the text. */
export function measure(source: CanvasImageSource, width: number, height: number) {
  const w = 800;
  const h = Math.round((height / width) * w);
  const { data } = sketch(source, w, h).paint.getImageData(0, 0, w, h);
  const grey = new Float32Array(w * h);
  let light = 0;
  for (let i = 0; i < grey.length; i++) {
    grey[i] = 0.299 * data[i * 4]! + 0.587 * data[i * 4 + 1]! + 0.114 * data[i * 4 + 2]!;
    light += grey[i]!;
  }
  const edges: number[] = [];
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      edges.push(Math.abs(4 * grey[i]! - grey[i - 1]! - grey[i + 1]! - grey[i - w]! - grey[i + w]!));
    }
  }
  edges.sort((a, b) => b - a);
  const busiest = edges.slice(0, Math.max(1, Math.round(edges.length * 0.01)));
  const brightness = light / grey.length;
  return { light: brightness, sharp: busiest.reduce((sum, edge) => sum + edge, 0) / busiest.length / Math.max(1, brightness) };
}

export async function takePhoto(chosen: Blob): Promise<Photo> {
  let picture: ImageBitmap;
  try {
    picture = await createImageBitmap(chosen);
  } catch {
    throw new Error("We can't open this file. Choose a photo in JPEG or PNG.");
  }
  const { width, height } = picture;
  const { light, sharp } = measure(picture, width, height);
  const scale = Math.min(1, LONGEST / Math.max(width, height));
  // Saving the photo again also removes hidden details, such as where it was taken.
  const { canvas } = sketch(picture, Math.round(width * scale), Math.round(height * scale));
  const file = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.9));
  if (!file) throw new Error("We can't open this file. Choose another photo.");

  const problem =
    Math.max(width, height) < SMALLEST
      ? "This photo is very small. Move closer and take it again."
      : light < DARK
        ? "This photo is too dark. Take it again in brighter light."
        : sharp < BLURRY
          ? "This photo is blurry. Hold the phone still and take it again."
          : undefined;
  return { file, preview: URL.createObjectURL(file), problem };
}
