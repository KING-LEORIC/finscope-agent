// v7.2 참조: 금액은 DecimalString 그대로, 표시와 필터 변환만 수행한다.
import type { Currency } from '../types';
export type DisplayScale = 'base' | 'man' | 'eok' | 'jo';
const shifts: Record<DisplayScale, number> = {base:0, man:4, eok:8, jo:12};
const labels: Record<DisplayScale,string> = {base:'',man:'만',eok:'억',jo:'조'};
const names: Record<Currency,string> = {KRW:'원',USD:'달러',CNY:'위안',JPY:'엔'};
const decimal = /^-?[0-9]+(?:\.[0-9]+)?$(?![\s\S])/;
function parts(value: string) {
  if(value.length>128 || !decimal.test(value))throw new Error('Invalid decimal');
  const negative=value.startsWith('-');
  const [whole,fraction='']=(negative?value.slice(1):value).split('.');
  return {negative,whole,fraction};
}
function canonical(negative:boolean, whole:string, fraction:string):string {
  whole=whole.replace(/^0+(?=[0-9])/,'')||'0';
  fraction=fraction.replace(/0+$/,'');
  return (negative&&(whole!=='0'||fraction)?'-':'')+whole+(fraction?'.'+fraction:'');
}
// UI 표시만 2자리 HALF_UP; base는 원문 정밀도 유지. null과 0을 구분한다.
export function formatCurrencyAmount(value:string|null,currency:Currency,scale:DisplayScale='base'):string {
  if(value===null)return 'N/A';
  const {negative,whole,fraction}=parts(value);
  let w=whole, f=fraction;
  const shift=shifts[scale];
  if(shift){
    const digits=whole.padStart(shift+1,'0');
    w=digits.slice(0,-shift); f=digits.slice(-shift)+fraction;
    let hundredths=BigInt(w)*100n+BigInt(f.padEnd(2,'0').slice(0,2));
    if((f[2]??'0')>='5')hundredths+=1n;
    w=String(hundredths/100n);f=String(hundredths%100n).padStart(2,'0');
  }
  const [a,b]=canonical(negative,w,f).split('.');
  return a.replace(/\B(?=(\d{3})+(?!\d))/g,',')+(b?'.'+b:'')+labels[scale]+' '+names[currency];
}
// 필터 입력을 기본 통화 단위의 정확한 문자열로 변환. 환율 변환/반올림 금지.
export function toBaseAmount(value:string,scale:DisplayScale='base'):string {
  const {negative,whole,fraction}=parts(value);
  const shift=shifts[scale];
  const out=canonical(negative,whole+fraction.padEnd(shift,'0').slice(0,shift),fraction.slice(shift));
  if(out.length>128)throw new Error('Decimal exceeds wire limit');
  return out;
}
