type Node = any;
export interface TextareaProps {
  label?: string;
  helper?: string;
  error?: boolean | string;
  id?: string;
  rows?: number;
  placeholder?: string;
  value?: string;
  defaultValue?: string;
  disabled?: boolean;
  required?: boolean;
  onChange?: (e: any) => void;
  className?: string;
  [key: string]: any;
}
export declare function Textarea(props: TextareaProps): Node;
