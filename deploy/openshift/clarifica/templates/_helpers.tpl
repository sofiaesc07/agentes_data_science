{{- define "clarifica.labels" -}}
app.kubernetes.io/name: clarifica
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
