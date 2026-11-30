// Declarações para importar arquivos CSS (usados pela versão web do app).
declare module '*.module.css' {
  const classes: Record<string, string>;
  export default classes;
}
declare module '*.css';
