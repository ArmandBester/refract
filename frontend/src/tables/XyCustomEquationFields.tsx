export default function XyCustomEquationFields({
  expression,
  onExpressionChange,
  parametersDraft,
  onParametersChange,
}: {
  expression: string;
  onExpressionChange: (value: string) => void;
  parametersDraft: string;
  onParametersChange: (value: string) => void;
}) {
  return (
    <>
      <div>
        <label htmlFor="xy-custom-expression">Custom expression (Y =)</label>
        <input
          id="xy-custom-expression"
          type="text"
          placeholder="a + b * X"
          value={expression}
          onChange={(event) => onExpressionChange(event.target.value)}
        />
      </div>
      <div>
        <label htmlFor="xy-custom-parameters">Parameters (comma separated)</label>
        <input
          id="xy-custom-parameters"
          type="text"
          placeholder="a, b"
          value={parametersDraft}
          onChange={(event) => onParametersChange(event.target.value)}
        />
      </div>
    </>
  );
}
