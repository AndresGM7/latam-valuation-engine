/**
 * Step 7 — Key Resources + Activities + Partners (the three blocks of
 * the BMC that describe the cost side of the model), each followed by the
 * plan questions of its block: assets and people, capacity and overheads,
 * and the terms agreed with suppliers.
 */

import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";

import { ActivityCostCard, AssetsCard, PartnerTermsCard, StaffCard } from "../planFields";
import { Card, StepHeader, TextField, WizardFooter } from "../ui";
import { useLiveWords } from "../../lib/livePreview";
import { useWizard } from "../../lib/wizardStore";
import type { StepProps } from "./WelcomeStep";

const resourceSchema = z.object({
  name: z.string().min(1, "Requerido"),
  resource_type: z.string().default(""),
  description: z.string().default(""),
});
const activitySchema = z.object({
  name: z.string().min(1, "Requerido"),
  description: z.string().default(""),
});
const partnerSchema = z.object({
  name: z.string().min(1, "Requerido"),
  partner_type: z.string().default(""),
  description: z.string().default(""),
});

const formSchema = z.object({
  resources: z.array(resourceSchema),
  activities: z.array(activitySchema),
  partners: z.array(partnerSchema),
});

type FormData = z.infer<typeof formSchema>;

const emptyResource = { name: "", resource_type: "", description: "" };
const emptyActivity = { name: "", description: "" };
const emptyPartner = { name: "", partner_type: "", description: "" };

export function KeyBlocksStep({ goNext, goBack }: StepProps) {
  const { state, dispatch } = useWizard();

  const { control, handleSubmit, formState } = useForm<FormData>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      resources:
        state.key_resources.length > 0
          ? (state.key_resources as unknown as FormData["resources"])
          : [],
      activities:
        state.key_activities.length > 0
          ? (state.key_activities as unknown as FormData["activities"])
          : [],
      partners:
        state.key_partners.length > 0
          ? (state.key_partners as unknown as FormData["partners"])
          : [],
    },
    mode: "onSubmit",
  });

  const resources = useFieldArray({ control, name: "resources" });
  const activities = useFieldArray({ control, name: "activities" });
  const partners = useFieldArray({ control, name: "partners" });
  useLiveWords("resources", (useWatch({ control, name: "resources" }) ?? []).map((r) => r?.name));
  useLiveWords("activities", (useWatch({ control, name: "activities" }) ?? []).map((a) => a?.name));
  useLiveWords("partners", (useWatch({ control, name: "partners" }) ?? []).map((p) => p?.name));

  const errors = formState.errors;

  const onSubmit = handleSubmit((data) => {
    dispatch({ type: "SET_KEY_RESOURCES", payload: data.resources });
    dispatch({ type: "SET_KEY_ACTIVITIES", payload: data.activities });
    dispatch({ type: "SET_KEY_PARTNERS", payload: data.partners });
    goNext();
  });

  return (
    <form onSubmit={onSubmit}>
      <StepHeader
        step={7}
        total={11}
        title="Recursos, actividades y socios clave"
        subtitle="Los 3 bloques del lado de la operación en el lienzo. Debajo de cada uno, lo que cuesta: activos y personas, capacidad y gastos, y cómo pagas a tus proveedores."
      />

      {/* KEY RESOURCES */}
      <Card
        className="mb-6"
        title="Recursos clave"
        subtitle="Activos indispensables: físicos, intelectuales, humanos, financieros."
      >
        {resources.fields.length === 0 && (
          <p className="mb-3 font-mono text-2xs text-navy-500">
            Ejemplos: equipo fundador, patentes, servidores en la nube, inventario inicial.
          </p>
        )}
        {resources.fields.map((f, idx) => {
          const err = errors.resources?.[idx];
          return (
            <div key={f.id} className="mb-3 grid grid-cols-1 gap-3 border-b border-navy-100 pb-3 last:border-0 md:grid-cols-3">
              <Controller
                control={control}
                name={`resources.${idx}.name`}
                render={({ field }) => (
                  <TextField
                    label="Nombre"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Ej. Horno industrial"
                    error={err?.name?.message}
                  />
                )}
              />
              <Controller
                control={control}
                name={`resources.${idx}.resource_type`}
                render={({ field }) => (
                  <TextField
                    label="Tipo"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Física, intelectual, humana o financiera"
                  />
                )}
              />
              <Controller
                control={control}
                name={`resources.${idx}.description`}
                render={({ field }) => (
                  <TextField
                    label="Descripción"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Detalles"
                  />
                )}
              />
              <div className="flex justify-end md:col-span-full">
                <button
                  type="button"
                  onClick={() => resources.remove(idx)}
                  className="text-xs text-red-600 hover:underline"
                >
                  Quitar
                </button>
              </div>
            </div>
          );
        })}
        <button
          type="button"
          onClick={() => resources.append(emptyResource)}
          className="text-xs px-3 py-1 rounded border border-navy-200 hover:bg-navy-50"
        >
          + Agregar recurso
        </button>
      </Card>

      <AssetsCard />
      <StaffCard />

      {/* KEY ACTIVITIES */}
      <Card
        className="mb-6"
        title="Actividades clave"
        subtitle="Lo que la empresa hace todos los días para cumplir su propuesta de valor."
      >
        {activities.fields.length === 0 && (
          <p className="mb-3 font-mono text-2xs text-navy-500">
            Ejemplos: desarrollo de producto, marketing de contenidos, preparación y despacho de pedidos.
          </p>
        )}
        {activities.fields.map((f, idx) => {
          const err = errors.activities?.[idx];
          return (
            <div key={f.id} className="mb-3 grid grid-cols-1 gap-3 border-b border-navy-100 pb-3 last:border-0 md:grid-cols-2">
              <Controller
                control={control}
                name={`activities.${idx}.name`}
                render={({ field }) => (
                  <TextField
                    label="Nombre"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Ej. Desarrollo de producto"
                    error={err?.name?.message}
                  />
                )}
              />
              <Controller
                control={control}
                name={`activities.${idx}.description`}
                render={({ field }) => (
                  <TextField
                    label="Descripción"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Detalles"
                  />
                )}
              />
              <div className="flex justify-end md:col-span-full">
                <button
                  type="button"
                  onClick={() => activities.remove(idx)}
                  className="text-xs text-red-600 hover:underline"
                >
                  Quitar
                </button>
              </div>
            </div>
          );
        })}
        <button
          type="button"
          onClick={() => activities.append(emptyActivity)}
          className="text-xs px-3 py-1 rounded border border-navy-200 hover:bg-navy-50"
        >
          + Agregar actividad
        </button>
      </Card>

      <ActivityCostCard />

      {/* KEY PARTNERS */}
      <Card
        className="mb-6"
        title="Socios clave"
        subtitle="Proveedores, distribuidores, aliados y empresas con las que te asocias."
      >
        {partners.fields.length === 0 && (
          <p className="mb-3 font-mono text-2xs text-navy-500">
            Ejemplos: proveedor de logística, agencia de marketing, aliado estratégico.
          </p>
        )}
        {partners.fields.map((f, idx) => {
          const err = errors.partners?.[idx];
          return (
            <div key={f.id} className="mb-3 grid grid-cols-1 gap-3 border-b border-navy-100 pb-3 last:border-0 md:grid-cols-3">
              <Controller
                control={control}
                name={`partners.${idx}.name`}
                render={({ field }) => (
                  <TextField
                    label="Nombre"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Ej. Coordinadora Mercantil"
                    error={err?.name?.message}
                  />
                )}
              />
              <Controller
                control={control}
                name={`partners.${idx}.partner_type`}
                render={({ field }) => (
                  <TextField
                    label="Tipo"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Proveedor, distribuidor o aliado"
                  />
                )}
              />
              <Controller
                control={control}
                name={`partners.${idx}.description`}
                render={({ field }) => (
                  <TextField
                    label="Descripción"
                    value={field.value ?? ""}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    placeholder="Detalles"
                  />
                )}
              />
              <div className="flex justify-end md:col-span-full">
                <button
                  type="button"
                  onClick={() => partners.remove(idx)}
                  className="text-xs text-red-600 hover:underline"
                >
                  Quitar
                </button>
              </div>
            </div>
          );
        })}
        <button
          type="button"
          onClick={() => partners.append(emptyPartner)}
          className="text-xs px-3 py-1 rounded border border-navy-200 hover:bg-navy-50"
        >
          + Agregar socio
        </button>
      </Card>

      <PartnerTermsCard />

      <WizardFooter onBack={goBack} onNext={() => onSubmit()} />
    </form>
  );
}
