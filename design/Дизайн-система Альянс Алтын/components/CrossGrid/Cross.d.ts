type Node = any;
export interface CrossProps {
  /** orange (labels, static blocks) · gray #CBCBCB (interactive cards before hover) · white (over photo) · black */
  color?: 'orange' | 'gray' | 'white' | 'black';
  /** md = 40px pad / 12×2 bars (desktop) · sm = 20px pad / 10×1 (mobile) */
  size?: 'md' | 'sm';
  /** pad fill — must match the surface behind the line */
  bg?: 'white' | 'transparent' | 'inherit' | 'surface' | 'dark';
  className?: string;
  [key: string]: any;
}
export declare function Cross(props: CrossProps): Node;
