export default function XyCustomEquationFields({
  expression,
  onExpressionChange,
  parametersDraft,
  onParametersChange,
  idPrefix = "xy",
}: {
  expression: string;
  onExpressionChange: (value: string) => void;
  parametersDraft: string;
  onParametersChange: (value: string) => void;
  idPrefix?: string;
}) {
  return (
    <>
      <div>
        <label htmlFor={`${idPrefix}-custom-expression`}>Custom expression (Y =)</label>
        <input
          id={`${idPrefix}-custom-expression`}
          type="text"
          placeholder="a + b * X"
          value={expression}
          onChange={(event) => onExpressionChange(event.target.value)}
        />
      </div>
      <div>
        <label htmlFor={`${idPrefix}-custom-parameters`}>Parameters (comma separated)</label>
        <input
          id={`${idPrefix}-custom-parameters`}
          type="text"
          placeholder="a, b"
          value={parametersDraft}
          onChange={(event) => onParametersChange(event.target.value)}
        />
      </div>
    </>
  );
}
