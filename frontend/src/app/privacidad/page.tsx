import { LegalPage } from "@/components/legal";

export const metadata = { title: "Política de privacidad" };

export default function Privacy() {
  return (
    <LegalPage title="Política de tratamiento de datos personales">
      <p>Versión 2026-12. Elaborada con referencia a la Ley 1581 de 2012 y sus decretos reglamentarios en Colombia.</p>
      <h2>Datos que tratamos</h2>
      <p>Nombre, correo electrónico, teléfono opcional, empresa, NIT y datos de uso necesarios para prestar el servicio. No solicitamos datos sensibles.</p>
      <h2>Finalidades</h2>
      <p>Crear y administrar la cuenta, enviar alertas de vencimiento y comunicaciones del servicio, dar soporte, mantener la seguridad y cumplir obligaciones legales.</p>
      <h2>Derechos del titular</h2>
      <p>Puedes conocer, actualizar, rectificar y solicitar la supresión de tus datos, así como revocar la autorización, cuando no exista un deber legal o contractual de conservarlos.</p>
      <h2>Seguridad</h2>
      <p>Aplicamos controles técnicos y administrativos razonables, como cifrado en tránsito, aislamiento de datos entre organizaciones y registro de auditoría.</p>
      <h2>Contacto</h2>
      <p>El canal de atención de solicitudes de titulares se publicará antes de la salida a producción.</p>
    </LegalPage>
  );
}
