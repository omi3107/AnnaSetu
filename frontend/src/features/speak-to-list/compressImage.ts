/** Shrink a photo on the device before upload (long edge ~1600 px, JPEG), spec D26. */
export const LONG_EDGE_PX = 1600;

export async function compressImage(file: File, longEdge = LONG_EDGE_PX, quality = 0.8): Promise<Blob> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, longEdge / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext('2d')?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('Could not compress photo'))), 'image/jpeg', quality),
  );
}
