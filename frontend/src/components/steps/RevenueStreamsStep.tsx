/**
 * Step 6 — Revenue Streams.
 *
 * Each stream says how money comes in. The numbers are the plan's: how much
 * of the market the business wins and how fast it grows.
 */

import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

import { DemandCard, SeasonalityCard } from "../planFields";
import { Card, StepHeader, TextField, WizardFooter } from "../ui";
import { useLiveWords } from "../../lib/livePreview";
import { useWizard } from "../../lib/wizardStore";
import type { StepProps } from "./WelcomeStep";

const streamSchema = z.object({
  name: z.string().min(1, "Requerido"),
  stream_type: z.enum([
    "one_time_sale",
    "subscription",
    "usage_fee",
    "lending",
    "licensing",
    "advertising",
    "marketplace_commission",
    "leasing",
  ]),
  pricing_mechanism: z.string().default(""),
});

const formSchema = z.object({
  streams: z.array(streamSchema).min(1, "Mínimo 1 fuente de ingreso"),
});

type FormData = z.infer<typeof formSchema>;

const emptyStream = {
  name: "",
  stream_type: "subscription" as const,
  pricing_mechanism: "",
};

export function RevenueStreamsStep({ goNext, goBack }: StepProps) {
  const { state, dispatch } = useWizard();

  const { control, handleSubmit, formState } = useForm<FormData>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      streams:
        state.revenue_streams.length > 0
          ? (state.revenue_streams as unknown as FormData["streams"])
          : [emptyStream],
    },
    mode: "onSubmit",
  });

  const arr = useFieldArray({ control, name: "streams" });
  useLiveWords("revenue", (useWatch({ control, name: "streams" }) ?? []).map((s) => s?.name));
  const errors = formState.errors.streams;

  const onSubmit = handleSubmit((data) => {
    dispatch({ type: "SET_REVENUE_STREAMS", payload: data.streams });
    goNext();
  });

  return (
    <form onSubmit={onSubmit}>
      <StepHeader
        step={6}
        total={11}
        title="Fuentes de ingreso"
        subtitle="Cómo entra el dinero y cuánto del mercado esperas ganar. El plan no calcula cada fuente por separado: las trata como un solo mercado, con el precio promedio del paso 3."
      />

      {arr.fields.map((field, idx) => {
        const err = errors?.[idx];
        const stream = field;
        return (
          <Card key={stream.id} className="mb-4" title={`Fuente ${idx + 1}`}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Controller
                control={control}
                name={`streams.${idx}.name`}
                render={({ field: f }) => (
                  <TextField
                    label="Nombre"
                    value={f.value ?? ""}
                    onChange={f.onChange}
                    onBlur={f.onBlur}
                    placeholder="Ej. Suscripción mensual"
                    error={err?.name?.message}
                  />
                )}
              />
              <div>
                <label className="label">Tipo</label>
                <Controller
                  control={control}
                  name={`streams.${idx}.stream_type`}
                  render={({ field: f }) => (
                    <select
                      className="input"
                      value={f.value}
                      onChange={f.onChange}
                      onBlur={f.onBlur}
                    >
                      <option value="one_time_sale">Venta única</option>
                      <option value="subscription">Suscripción</option>
                      <option value="usage_fee">Uso / consumo</option>
                      <option value="lending">Préstamo</option>
                      <option value="licensing">Licencia</option>
                      <option value="advertising">Publicidad</option>
                      <option value="marketplace_commission">
                        Comisión marketplace
                      </option>
                      <option value="leasing">Leasing</option>
                    </select>
                  )}
                />
              </div>
              <Controller
                control={control}
                name={`streams.${idx}.pricing_mechanism`}
                render={({ field: f }) => (
                  <TextField
                    label="Cómo se cobra"
                    value={f.value ?? ""}
                    onChange={f.onChange}
                    onBlur={f.onBlur}
                    placeholder="Ej. pago por pedido, suscripción mensual, comisión por venta"
                    hint="En palabras: el precio en números va en el paso 3."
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
                  Quitar stream
                </button>
              )}
            </div>
          </Card>
        );
      })}

      <div className="mb-6">
        <button
          type="button"
          onClick={() => arr.append(emptyStream)}
          className="btn-secondary"
        >
          + Agregar fuente de ingreso
        </button>
      </div>

      <DemandCard />
      <SeasonalityCard />

      <WizardFooter onBack={goBack} onNext={() => onSubmit()} />
    </form>
  );
}
