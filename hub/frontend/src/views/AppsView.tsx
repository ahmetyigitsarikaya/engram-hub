import { IdeSyncPanel } from "../components/IdeSyncPanel";
import { useI18n } from "../i18n/I18nContext";

interface Props {
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function AppsView({ onActivity }: Props) {
  const { t } = useI18n();

  return (
    <div className="space-y-6">
      <div className="border-b border-hairline pb-5">
        <h1 className="text-2xl font-medium tracking-tight text-fg">{t("ide.title")}</h1>
        <p className="mt-1 text-sm text-fg-2">{t("ide.subtitle")}</p>
      </div>

      <IdeSyncPanel onActivity={onActivity} />
    </div>
  );
}
