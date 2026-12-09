type Node = any;
export interface Language { code: string; label: string }
export interface LangSwitchProps {
  /** default: ru / ky / en (site has three; the vacancy portal two) */
  languages?: Language[];
  value?: string;
  defaultValue?: string;
  onChange?: (code: string) => void;
  /** white round trigger for the transparent header over the hero */
  light?: boolean;
  /** dropdown alignment */
  align?: 'left' | 'right';
  className?: string;
  [key: string]: any;
}
export declare function LangSwitch(props: LangSwitchProps): Node;
