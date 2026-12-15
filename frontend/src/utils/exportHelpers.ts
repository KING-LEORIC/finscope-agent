// 클라이언트 사이드 복사(텍스트·PNG) 및 파일 다운로드(.md·.csv·.png) 공통 유틸리티

/**
 * CSV 셀 값의 쉼표·따옴표·줄바꿈을 안전하게 이스케이프
 */
export function escapeCsvCell(value: string): string {
  if (/[",\n\r]/.test(value)) {
    return `"${value.replace(/"/g, '""')}"`;
  }
  return value;
}

/**
 * 2차원 문자열 배열을 CSV 본문으로 직렬화
 */
export function buildCsv(rows: string[][]): string {
  return rows.map((row) => row.map(escapeCsvCell).join(',')).join('\n');
}

/**
 * 생성된 텍스트 또는 바이너리를 브라우저 Blob 다운로드로 저장
 */
export function triggerBlobDownload(content: BlobPart, filename: string, mimeType: string): void {
  const blob = content instanceof Blob ? content : new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/**
 * 마크다운(.md) 파일 다운로드
 */
export function triggerMarkdownDownload(content: string, filename: string): void {
  triggerBlobDownload(content, filename, 'text/markdown;charset=utf-8');
}

/**
 * 엑셀 한글 호환 UTF-8 BOM 포함 CSV(.csv) 파일 다운로드
 */
export function triggerCsvDownload(rows: string[][], filename: string): void {
  triggerBlobDownload(`\uFEFF${buildCsv(rows)}`, filename, 'text/csv;charset=utf-8');
}

/**
 * 텍스트를 클립보드에 복사
 */
export async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (!navigator.clipboard?.writeText) return false;
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * YYYYMMDD 형식의 오늘 날짜 태그 반환
 */
export function getTodayTag(): string {
  return new Date().toISOString().slice(0, 10).replace(/-/g, '');
}

/**
 * Recharts SVG 요소를 고해상도 PNG Blob으로 변환
 */
export async function svgElementToPngBlob(svg: SVGSVGElement, backgroundColor = '#ffffff'): Promise<Blob> {
  const rect = svg.getBoundingClientRect();
  const width = Math.max(1, Math.round(rect.width || Number(svg.getAttribute('width')) || 640));
  const height = Math.max(1, Math.round(rect.height || Number(svg.getAttribute('height')) || 280));
  const scale = 2;

  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  clone.setAttribute('width', String(width));
  clone.setAttribute('height', String(height));

  const serialized = new XMLSerializer().serializeToString(clone);
  const svgBlob = new Blob([serialized], { type: 'image/svg+xml;charset=utf-8' });
  const svgUrl = URL.createObjectURL(svgBlob);

  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = () => reject(new Error('SVG 이미지 변환에 실패했습니다.'));
      image.src = svgUrl;
    });

    const canvas = document.createElement('canvas');
    canvas.width = width * scale;
    canvas.height = height * scale;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas 2D 컨텍스트를 생성할 수 없습니다.');

    ctx.fillStyle = backgroundColor;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.scale(scale, scale);
    ctx.drawImage(img, 0, 0, width, height);

    const pngBlob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'));
    if (!pngBlob) throw new Error('PNG Blob 생성에 실패했습니다.');
    return pngBlob;
  } finally {
    URL.revokeObjectURL(svgUrl);
  }
}

/**
 * Recharts SVG 차트를 PNG 이미지로 클립보드에 복사
 */
export async function copySvgAsPngToClipboard(svg: SVGSVGElement, backgroundColor = '#ffffff'): Promise<boolean> {
  try {
    if (!navigator.clipboard?.write || typeof ClipboardItem === 'undefined') return false;
    const blob = await svgElementToPngBlob(svg, backgroundColor);
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
    return true;
  } catch {
    return false;
  }
}

/**
 * Recharts SVG 차트를 PNG 파일로 다운로드
 */
export async function downloadSvgAsPng(
  svg: SVGSVGElement,
  filename: string,
  backgroundColor = '#ffffff'
): Promise<boolean> {
  try {
    const blob = await svgElementToPngBlob(svg, backgroundColor);
    triggerBlobDownload(blob, filename, 'image/png');
    return true;
  } catch {
    return false;
  }
}