import { ComparisonOperator, LogicalOperator } from "./operations/types";

export type NodeParameterOption = {
    label: string;
    value: string;
};

export type NodeParameterSchema =
    | { kind: "enum"; options: readonly NodeParameterOption[] }
    | { kind: "text"; placeholder?: string };

interface NodeParameterInputProps {
    paramKey:   string;
    value:      unknown;
    schema?:    NodeParameterSchema;
    onChange:   (nextValue: string) => void;
}

const COMPARISON_OPTIONS = Object.entries(ComparisonOperator).map(([label, value]) => ({
    label,
    value,
}));

const LOGICAL_OPTIONS = Object.entries(LogicalOperator).map(([label, value]) => ({
    label,
    value,
}));

export const NODE_PARAMETER_SCHEMAS: Record<string, NodeParameterSchema> = {
    // The filter operation's API parameter is named `operator`.
    operator: { kind: "enum", options: COMPARISON_OPTIONS },
    comparisonOperator: { kind: "enum", options: COMPARISON_OPTIONS },
    logicalOperator: { kind: "enum", options: LOGICAL_OPTIONS },
};

export default function NodeParameterInput({ paramKey, value, schema, onChange }: NodeParameterInputProps) {
    const stringValue = typeof value === "string" ? value : "";

    if (schema?.kind === "enum") {
        return (
            <div>
                <label htmlFor={`param-${paramKey}`}>{paramKey}</label>
                <select
                id={`param-${paramKey}`}
                value={stringValue}
                onChange={(e) => onChange(e.target.value)}
                className="border border-back rounded-md px-3"
                >
                {
                    schema.options.map(opt => (
                        <option key={opt.value} value={opt.value}>
                            {opt.label}
                        </option>
                    ))
                }
                </select>
            </div>
        );
    }

    return (
        <div>
            <label htmlFor={`param-${paramKey}`}>{paramKey}</label>
            <input
            id={`param-${paramKey}`}
            type="text"
            value={stringValue}
            placeholder={schema?.placeholder}
            onChange={(e) => onChange(e.target.value)}
            className="border border-back rounded-md px-3"
            />
        </div>
    );
}
