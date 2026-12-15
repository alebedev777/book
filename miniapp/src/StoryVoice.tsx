import { WideComposeField } from "./WideComposeField";

const LIMIT = 2000;

export function StoryVoice({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (next: string) => void;
  placeholder: string;
}) {
  return (
    <WideComposeField
      className="story-voice"
      id="story-problem"
      label={
        <>
          История <span>опишите один конкретный случай</span>
        </>
      }
      value={value}
      onChange={onChange}
      placeholder={placeholder}
      maxLength={LIMIT}
    />
  );
}
