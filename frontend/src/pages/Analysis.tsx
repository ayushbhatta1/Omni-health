import { useState, type FormEvent } from 'react';
import { Alert, AlertIcon, Box, Button, Container, FormControl, FormHelperText, FormLabel, Heading, HStack, Input, Link, Stack, Text, Textarea, useColorModeValue } from '@chakra-ui/react';
import { Link as RouterLink, useSearchParams } from 'react-router-dom';
import { AnalysisResult } from '../components/AnalysisResult';
import { analyzeImage, analyzeAudio, analyzeVideo, analyzeText, type AnalysisResponse } from '../services/api';

const media = {
  image: { accept: 'image/png,image/jpeg,image/gif', formats: 'PNG, JPEG or GIF', send: analyzeImage },
  audio: { accept: 'audio/mpeg,audio/wav,audio/ogg,audio/mp4', formats: 'MP3, WAV, OGG or M4A', send: analyzeAudio },
  video: { accept: 'video/mp4,video/quicktime,video/x-msvideo,video/webm', formats: 'MP4, MOV, AVI or WebM', send: analyzeVideo },
};
type Mode = keyof typeof media | 'text';
const modes: Mode[] = ['image', 'audio', 'video', 'text'];

function Intake({ mode }: { mode: Mode }) {
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const bg = useColorModeValue('white', 'gray.800');

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || (mode === 'text' ? !text.trim() : !file)) return;
    setError('');
    setResult(null);
    if (file && (!file.size || file.size > 10 * 1024 * 1024)) {
      setError('Choose a nonempty file up to 10 MiB.');
      return;
    }
    setBusy(true);
    try {
      const response = mode === 'text' ? await analyzeText(text.trim()) : await media[mode].send(file!);
      setResult(response);
    } catch {
      setError('The analysis request failed. Check that the API is running and try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Stack spacing={5}>
      <Box as="form" onSubmit={submit} bg={bg} borderWidth="1px" borderRadius="lg" p={{ base: 4, md: 7 }}>
        <FormControl isRequired isDisabled={busy}>
          <FormLabel>{mode === 'text' ? 'Synthetic symptom description' : 'Sample ' + mode + ' file'}</FormLabel>
          {mode === 'text' ? (
            <Textarea rows={5} value={text} maxLength={5000} onChange={event => {
              setText(event.target.value); setResult(null); setError('');
            }} />
          ) : (
            <Input type="file" accept={media[mode].accept} py={1} onChange={event => {
              setFile(event.target.files?.[0] ?? null); setResult(null); setError('');
            }} />
          )}
          <FormHelperText>{mode === 'text' ? text.length + ' / 5000 characters' : media[mode].formats + ' · Up to 10 MiB'}</FormHelperText>
        </FormControl>
        <Button type="submit" mt={5} isLoading={busy} loadingText="Processing sample" isDisabled={mode === 'text' ? !text.trim() : !file}>
          Analyze sample
        </Button>
      </Box>
      {error && <Alert status="error" role="alert"><AlertIcon />{error}</Alert>}
      {result && <Box aria-live="polite"><AnalysisResult result={result} /></Box>}
    </Stack>
  );
}

export function Analysis() {
  const [params] = useSearchParams();
  const mode = modes.find(value => value === params.get('type')) ?? 'image';
  return (
    <Container maxW="3xl" py={{ base: 6, md: 12 }}>
      <Stack spacing={5}>
        <Heading as="h1">Sample analysis</Heading>
        <Text>Use synthetic or de-identified samples. Submitting sends your input to the configured API.</Text>
        <Text fontSize="md">
          <strong>Privacy:</strong> your input is sent only to the configured API. Text is processed in memory; files are
          written to a temporary file and deleted as soon as processing ends. The API keeps no history, database or logs
          of what you submit, and this page forgets the result when you leave or reload it.
        </Text>
        <HStack as="nav" aria-label="Input type" spacing={2} flexWrap="wrap">
          {modes.map(value => (
            <Link as={RouterLink} key={value} to={'/analysis?type=' + value} aria-current={mode === value ? 'page' : undefined}
              borderWidth="1px" px={3} py={2} borderRadius="md" fontWeight={mode === value ? 'bold' : 'normal'}
              borderColor={mode === value ? 'teal.500' : undefined}>
              {value[0].toUpperCase() + value.slice(1)}
            </Link>
          ))}
        </HStack>
        <Intake key={mode} mode={mode} />
      </Stack>
    </Container>
  );
}
