type Node = any;
export interface DecorLineProps {
  /** number of "+" pads (default 2) */
  plus?: number;
  /** gray #E9E9E9 line + #CBCBCB cross · white (over photo, 75% line) · orange · black */
  color?: 'gray' | 'white' | 'orange' | 'black';
  /** pad fill behind the cross (default transparent — line already stops 14px short) */
  crossBg?: 'white' | 'transparent' | 'inherit' | 'surface' | 'dark';
  /** md = 40px cross · sm = 20px (mobile) */
  size?: 'md' | 'sm';
  className?: string;
  [key: string]: any;
}
export declare function DecorLine(props: DecorLineProps): Node;
