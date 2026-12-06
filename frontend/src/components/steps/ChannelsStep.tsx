/**
 * Step 4 — Channels.
 *
 * Add 1+ channels across the 5 phases (awareness / evaluation / purchase /
 * delivery / after-sales), then what all of them cost together.
 */

import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

import { ChannelCostCard } from "../planFields";
import { Card, StepHeader, TextField, WizardFooter } from "../ui";
import { useLiveWords } from "../../lib/livePreview";
import { useWizard } from "../../lib/wizardStore";
import type { StepProps } from "./WelcomeStep";

const channelSchema = z.object({
  name: z.string().min(1, "Requerido"),
  channel_type: z.enum([
    "awareness",
    "evaluation",
    "purchase",
    "delivery",
    "after_sales",
  ]),
  description: z.string().default(""),
});

const formSchema = z.object({
  channels: z.array(channelSchema).min(1, "Mínimo 1 canal"),
});

type FormData = z.infer<typeof formSchema>;

const emptyChannel = {
  name: "",
  channel_type: "awareness" as const,
  description: "",
};

const PHASES: Array<{ value: FormData["channels"][number]["channel_type"]; label: string }> = [
  { value: "awareness", label: "Conocimiento: cómo se enteran" },
  { value: "evaluation", label: "Evaluación: cómo comparan tu propuesta" },
  { value: "purchase", label: "Compra: cómo compran" },
  { value: "delivery", label: "Entrega: cómo les llega el producto" },
  { value: "after_sales", label: "Posventa: cómo los atiendes después" },
];

export function ChannelsStep({ goNext, goBack }: StepProps) {
  const { state, dispatch } = useWizard();

  const { control, handleSubmit, formState } = useForm<FormData>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      channels:
        state.channels.length > 0
          ? (state.channels as unknown as FormData["channels"])
          : [emptyChannel],
    },
    mode: "onSubmit",
  });

  const arr = useFieldArray({ control, name: "channels" });
  useLiveWords("channels", (useWatch({ control, name: "channels" }) ?? []).map((c) => c?.name));
  const errors = formState.errors.channels;

  const onSubmit = handleSubmit((data) => {
    dispatch({ type: "SET_CHANNELS", payload: data.channels });
    goNext();
  });

  return (
    <form onSubmit={onSubmit}>
      <StepHeader
        step={4}
        total={11}
        title="Canales"
        subtitle="¿Cómo llega tu propuesta de valor al cliente? Cubre las cinco fases: conocimiento, evaluación, compra, entrega y posventa."
      />

      {arr.fields.map((field, idx) => {
        const err = errors?.[idx];
        return (
          <Card key={field.id} className="mb-4" title={`Canal ${idx + 1}`}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Controller
                control={control}
                name={`channels.${idx}.name`}
                render={({ field: f }) => (
                  <TextField
                    label="Nombre del canal"
                    value={f.value ?? ""}
                    onChange={f.onChange}
                    onBlur={f.onBlur}
                    placeholder="Ej. Instagram orgánico"
                    error={err?.name?.message}
                  />
                )}
              />
              <div>
                <label className="label">Fase</label>
                <Controller
                  control={control}
                  name={`channels.${idx}.channel_type`}
                  render={({ field: f }) => (
                    <select
                      className="input"
                      value={f.value}
                      onChange={f.onChange}
                      onBlur={f.onBlur}
                    >
                      {PHASES.map((p) => (
                        <option key={p.value} value={p.value}>
                          {p.label}
                        </option>
                      ))}
                    </select>
                  )}
                />
              </div>
              <Controller
                control={control}
                name={`channels.${idx}.description`}
                render={({ field: f }) => (
                  <TextField
                    label="Descripción"
                    value={f.value ?? ""}
                    onChange={f.onChange}
                    onBlur={f.onBlur}
                    placeholder="Detalles operativos"
                  />
                )}
              />
            </div>
            <div className="mt-3 text-right">
              {arr.fields.length > 1 && (
                <button
                  type="button"
                  onClick={() => arr.remove(idx)}
                  className="text-xs text-red-600 hover:underline"
                >
                  Quitar canal
                </button>
              )}
            </div>
          </Card>
        );
      })}

      <div className="mb-6">
        <button
          type="button"
          onClick={() => arr.append(emptyChannel)}
          className="btn-secondary"
        >
          + Agregar canal
        </button>
      </div>

      <ChannelCostCard />

      <WizardFooter onBack={goBack} onNext={() => onSubmit()} />
    </form>
  );
}
