type Node = any;
export interface ButtonProps {
  /** primary = yellow #FCB018 · secondary = orange #FF760D · inverted = #262626 · white · outline (1px #262626) · filter (dark, 12px) · text (caps 14/500, underline grows on hover) · icon (round) */
  variant?: 'primary' | 'secondary' | 'inverted' | 'white' | 'outline' | 'filter' | 'text' | 'icon';
  /** big = 16/36 padding, radius 16 (≈50px tall) · small = radius 12 */
  size?: 'big' | 'small';
  /** icon variant only: yellow circle */
  tone?: 'default' | 'yellow';
  /** flips outline/text/icon colours for dark or photo backgrounds */
  onDark?: boolean;
  /** leading icon node (20px sprite icon) */
  icon?: Node;
  /** superscript counter, e.g. "Все вакансии (20)" */
  counter?: number | string;
  href?: string;
  as?: string;
  disabled?: boolean;
  type?: 'button' | 'submit' | 'reset';
  onClick?: (e: any) => void;
  className?: string;
  children?: Node;
  [key: string]: any;
}
export declare function Button(props: ButtonProps): Node;
