type Node = any;
export interface RadioProps {
  label?: Node;
  name?: string;
  value?: string;
  checked?: boolean;
  defaultChecked?: boolean;
  disabled?: boolean;
  onChange?: (e: any) => void;
  className?: string;
  [key: string]: any;
}
export declare function Radio(props: RadioProps): Node;
