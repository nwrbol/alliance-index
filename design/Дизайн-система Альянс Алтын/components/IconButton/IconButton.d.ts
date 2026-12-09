type Node = any;
export interface IconButtonProps {
  /** primary = yellow · secondary = #262626 · no-back-white / no-back-black = transparent, fill on hover · inverted = round outline on photo */
  variant?: 'primary' | 'secondary' | 'no-back-white' | 'no-back-black' | 'inverted';
  /** big = 40px, icon 20 · small = 24px, icon 16 */
  size?: 'big' | 'small';
  /** force circle */
  round?: boolean;
  /** short text instead of an icon, e.g. "RU" */
  label?: string;
  href?: string;
  as?: string;
  'aria-label'?: string;
  disabled?: boolean;
  onClick?: (e: any) => void;
  className?: string;
  /** the 20px icon */
  children?: Node;
  [key: string]: any;
}
export declare function IconButton(props: IconButtonProps): Node;
