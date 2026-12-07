// Playwright 브라우저 E2E 테스트 및 단언문 참조 목적
// - expect, test : 실제 Chromium 브라우저에서 탐색→상세→근거→비교→Agent 흐름 검증
import { expect, test } from '@playwright/test';

/**
 * 실제 브라우저 환경에서 초기 자동 목록 조회, 상세·근거 모달, 2개 이상 비교 및 AI Agent 흐름을 검증하는 E2E 스펙
 */

test.describe('FinSight AI 핵심 E2E 시나리오', () => {
  test('초기 목록 자동 조회 → 상세·근거 모달 → 2개 기업 비교 → Agent 질의 흐름이 동작한다', async ({ page }) => {
    // 1. 탐색 화면 진입 및 초기 자동 목록 조회 확인
    await page.goto('/');
    await expect(page.getByRole('heading', { name: '기업 탐색' })).toBeVisible();
    await expect(page.getByText(/검색 결과/)).toBeVisible();

    // 2. 첫 번째 기업 선택 후 상세 화면 이동 및 근거 모달 확인
    const checkboxes = page.locator('tbody input[type="checkbox"]');
    await expect(checkboxes.first()).toBeVisible();
    const firstCompanyLink = page.locator('tbody tr').first().locator('a');
    await firstCompanyLink.click();

    await expect(page).toHaveURL(/\/companies\/\d{8}/);
    await expect(page.getByRole('heading', { name: '핵심 재무비율' })).toBeVisible();

    const evidenceBtn = page.getByRole('button', { name: /근거 보기/ }).first();
    await evidenceBtn.click();
    await expect(page.getByRole('dialog')).toBeVisible();
    // 파생 지표는 분자·분모 2개 이상의 근거를 반환하므로 첫 번째 항목 기준으로 가시성 확인
    await expect(page.getByText(/원문 금액:/).first()).toBeVisible();
    await page.getByRole('button', { name: '근거 모달 닫기' }).click();
    await expect(page.getByRole('dialog')).toBeHidden();

    // 3. 탐색으로 복귀해 2개 기업 선택 후 비교 화면 확인
    await page.getByRole('link', { name: /기업 탐색으로 돌아가기/ }).click();
    await expect(page).toHaveURL('/');
    await expect(checkboxes.nth(1)).toBeVisible();
    await checkboxes.nth(0).check();
    await checkboxes.nth(1).check();

    await page.getByRole('link', { name: /선택 기업 비교 \(2\/5\)/ }).click();
    await expect(page).toHaveURL('/compare');
    await expect(page.getByText(/비교 기준:/)).toBeVisible();

    // 4. AI Agent 화면 이동 및 질의 응답 확인
    await page.getByRole('link', { name: 'AI Agent' }).click();
    await expect(page).toHaveURL('/agent');
    await page.getByLabel('AI Agent 질문 입력').fill('영업이익률 10% 이상 기업 찾아줘');
    await page.getByRole('button', { name: '질문하기' }).click();
    await expect(page.getByText(/Q\. 영업이익률 10% 이상 기업 찾아줘/)).toBeVisible();
  });
});

/**
 * Mock 모드와 실서버 연동 모드 모두에서 동일한 사용자 여정(탐색→상세→근거→비교→Agent)을 재현하는 E2E 테스트
 */