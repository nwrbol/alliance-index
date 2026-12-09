type Node = any;
export interface SelectOption { value: string; label: string }
export interface SelectProps {
  label?: string;
  helper?: string;
  error?: boolean | string;
  id?: string;
  options: Array<string | SelectOption>;
  /** rendered as the empty first option, shown in grey */
  placeholder?: string;
  value?: string;
  defaultValue?: string;
  disabled?: boolean;
  onChange?: (e: any) => void;
  className?: string;
  [key: string]: any;
}
export declare function Select(props: SelectProps): Node;
