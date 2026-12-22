/**
 * Step 3 — Value Proposition.
 *
 * Lets the entrepreneur fill out the value block (products/services, what
 * the product relieves and creates for the customer) and the headline + alternatives.
 *
 * Targets the segment names picked in step 2 — the smallest viable audience.
 */

import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { clsx } from "clsx";

import { Card, StepHeader, TextField, WizardFooter } from "../ui";
import { OfferCard } from "../planFields";
import { useLiveWords } from "../../lib/livePreview";
import { useWizard } from "../../lib/wizardStore";
import type { StepProps } from "./WelcomeStep";

const valuePropSchema = z.object({
  headline: z.string().min(5, "El titular debe tener al menos 5 caracteres"),
  description: z.string().default(""),
  products_services: z
    .array(z.object({ value: z.string().min(1, "Requerido") }))
    .min(1, "Define al menos un producto o servicio"),
  pain_relievers: z.array(z.object({ value: z.string().min(1) })),
  gain_creators: z.array(z.object({ value: z.string().min(1) })),
  target_segment_names: z.array(z.string()),
  alternatives: z.array(z.object({ value: z.string() })),
});

const formSchema = z.object({
  value_propositions: z.array(valuePropSchema).min(1),
});

type FormData = z.infer<typeof formSchema>;

export function ValuePropositionStep({ goNext, goBack }: StepProps) {
  const { state, dispatch } = useWizard();
  const segments = state.customer_segments;
  const segmentNames = segments.map((s) => s.name).filter(Boolean);

  const { control, handleSubmit, formState } = useForm<FormData>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      value_propositions:
        state.value_propositions.length > 0
          ? (state.value_propositions.map((vp) => ({
              headline: vp.headline,
              description: vp.description,
              products_services: vp.products_services.map((value) => ({ value })),
              pain_relievers: vp.pain_relievers.map((value) => ({ value })),
              gain_creators: vp.gain_creators.map((value) => ({ value })),
              target_segment_names: vp.target_segment_names,
              alternatives: vp.alternatives.map((value) => ({ value })),
            })) as unknown as FormData["value_propositions"])
          : [
              {
                headline: "",
                description: "",
                products_services: [{ value: "" }],
                pain_relievers: [],
                gain_creators: [],
                target_segment_names: segmentNames.slice(0, 1),
                alternatives: [],
              },
            ],
    },
    mode: "onSubmit",
  });

  const vpArr = useFieldArray({ control, name: "value_propositions" });
  useLiveWords(
    "value",
    (useWatch({ control, name: "value_propositions" }) ?? []).map((v) => v?.headline || v?.description),
  );
  const errs = formState.errors.value_propositions?.[0];

  const onSubmit = handleSubmit((data) => {
    const vps = data.value_propositions.map((vp) => ({
      headline: vp.headline,
      description: vp.description,
      products_services: vp.products_services.map((p) => p.value),
      pain_relievers: vp.pain_relievers.map((p) => p.value),
      gain_creators: vp.gain_creators.map((p) => p.value),
      target_segment_names: vp.target_segment_names,
      alternatives: vp.alternatives.map((p) => p.value),
    }));
    dispatch({ type: "SET_VALUE_PROPOSITIONS", payload: vps });
    goNext();
  });

  return (
    <form onSubmit={onSubmit}>
      <StepHeader
        step={3}
        total={11}
        title="Propuesta de valor"
        subtitle="Qué ofreces y cómo responde a lo que tu cliente necesita, a lo que le frustra y al beneficio que busca."
      />

      {vpArr.fields.map((field, idx) => (
        <Card key={field.id} className="mb-6" title={`Propuesta de valor ${idx + 1}`}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Controller
              control={control}
              name={`value_propositions.${idx}.headline`}
              render={({ field }) => (
                <TextField
                  label="La propuesta en una oración"
                  value={field.value ?? ""}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  placeholder="Ej. Conectamos cafeterías de especialidad con caficultores de finca en 7 días."
                  error={errs?.headline?.message}
                />
              )}
            />
            <Controller
              control={control}
              name={`value_propositions.${idx}.description`}
              render={({ field }) => (
                <TextField
                  label="Descripción (1-2 frases)"
                  value={field.value ?? ""}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  placeholder="Contexto y diferenciación."
                />
              )}
            />
          </div>

          <div className="mt-5">
            <label className="label">Segmentos objetivo</label>
            {segmentNames.length === 0 ? (
              <p className="font-mono text-2xs text-navy-500">
                Aún no definiste segmentos en el paso anterior. Vuelve y agrega al
                menos uno.
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {segmentNames.map((name) => (
                  <SegmentChip
                    key={name}
                    name={name}
                    control={control}
                    vpIndex={idx}
                  />
                ))}
              </div>
            )}
          </div>

          <StringListInput
            title="Productos / servicios"
            subtitle="Qué entregas concretamente"
            fieldName={`value_propositions.${idx}.products_services`}
            control={control}
            error={errs?.products_services?.message as string | undefined}
            placeholder="Ej. Plataforma en línea para comprar café verde"
          />
          <StringListInput
            title="¿Qué alivia tu producto?"
            subtitle="Una respuesta por cada frustración del segmento"
            fieldName={`value_propositions.${idx}.pain_relievers`}
            control={control}
            placeholder="Ej. Trazabilidad de cada lote, de la finca al puerto"
          />
          <StringListInput
            title="¿Qué beneficio crea?"
            subtitle="Lo que tu producto le agrega a tu cliente"
            fieldName={`value_propositions.${idx}.gain_creators`}
            control={control}
            placeholder="Ej. Catación virtual mensual con productores"
          />
          <StringListInput
            title="Alternativas / competencia"
            subtitle="Qué opciones tiene el cliente hoy si no te elige"
            fieldName={`value_propositions.${idx}.alternatives`}
            control={control}
            placeholder="Ej. Importadores tradicionales, plataformas globales"
          />
        </Card>
      ))}

      {vpArr.fields.length < 3 && (
        <div className="mb-6">
          <button
            type="button"
            onClick={() =>
              vpArr.append({
                headline: "",
                description: "",
                products_services: [{ value: "" }],
                pain_relievers: [],
                gain_creators: [],
                target_segment_names: [],
                alternatives: [],
              })
            }
            className="btn-secondary"
          >
            + Agregar propuesta de valor
          </button>
        </div>
      )}

      <OfferCard />

      <WizardFooter onBack={goBack} onNext={() => onSubmit()} />
    </form>
  );
}

function SegmentChip({
  name,
  control,
  vpIndex,
}: {
  name: string;
  control: ReturnType<typeof useForm<FormData>>["control"];
  vpIndex: number;
}) {
  return (
    <Controller
      control={control}
      name={`value_propositions.${vpIndex}.target_segment_names`}
      render={({ field }) => {
        const selected = (field.value ?? []).includes(name);
        return (
          <button
            type="button"
            onClick={() => {
              const current = field.value ?? [];
              field.onChange(
                selected
                  ? current.filter((n) => n !== name)
                  : [...current, name],
              );
            }}
            className={clsx(
              "px-3 py-1.5 rounded-full text-sm font-medium border transition-colors",
              selected
                ? "border-accent-500 bg-accent-500/10 text-accent-700"
                : "border-navy-200 text-navy-700 hover:border-navy-500",
            )}
          >
            {name}
          </button>
        );
      }}
    />
  );
}

function StringListInput({
  title,
  subtitle,
  fieldName,
  control,
  error,
  placeholder,
}: {
  title: string;
  subtitle: string;
  fieldName: `value_propositions.${number}.${"products_services" | "pain_relievers" | "gain_creators" | "alternatives"}`;
  control: ReturnType<typeof useForm<FormData>>["control"];
  error?: string;
  placeholder?: string;
}) {
  const arr = useFieldArray({ control, name: fieldName });
  return (
    <div className="mt-6 pt-6 border-t border-navy-100">
      <div className="flex items-start justify-between mb-3">
        <div>
          <h3 className="text-base font-medium text-navy-900">
            {title}
          </h3>
          <p className="text-xs text-navy-500">{subtitle}</p>
        </div>
        <button
          type="button"
          onClick={() => arr.append({ value: "" })}
          className="text-xs px-3 py-1 rounded border border-navy-200 hover:bg-navy-50"
        >
          + Agregar
        </button>
      </div>
      <div className="space-y-2">
        {arr.fields.length === 0 && (
          <p className="text-xs text-navy-400">Todavía nada anotado.</p>
        )}
        {arr.fields.map((f, i) => (
          <div key={f.id} className="flex gap-2">
            <Controller
              control={control}
              name={`${fieldName}.${i}.value`}
              render={({ field }) => (
                <input
                  className="input flex-1"
                  placeholder={placeholder}
                  value={field.value ?? ""}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                />
              )}
            />
            <button
              type="button"
              onClick={() => arr.remove(i)}
              className="text-xs text-red-600 hover:underline px-2"
              aria-label="Quitar"
            >
              Quitar
            </button>
          </div>
        ))}
        {error && <p className="text-xs text-red-600">{error}</p>}
      </div>
    </div>
  );
}
